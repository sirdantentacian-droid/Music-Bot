from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from enum import Enum

import discord

from bot.errors import UserError

log = logging.getLogger(__name__)

FFMPEG_BEFORE = "-nostdin -reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5"
FFMPEG_OPTIONS = "-vn"
IDLE_SECONDS = 180


class LoopMode(str, Enum):
    OFF = "off"
    SONG = "song"
    QUEUE = "queue"


@dataclass(slots=True)
class Track:
    title: str
    artist: str
    stream_url: str
    page_url: str
    art_url: str | None
    duration: int | None
    requester_id: int
    requester_name: str


class GuildPlayer:
    """One server's queue. Voice work stays on Discord's event loop."""

    def __init__(self, bot: discord.Client, guild_id: int) -> None:
        self.bot = bot
        self.guild_id = guild_id
        self.queue: list[Track] = []
        self.current: Track | None = None
        self.loop = LoopMode.OFF
        self.volume = 0.6
        self.voice: discord.VoiceClient | None = None
        self.text_channel_id: int | None = None
        self.started_at: float | None = None
        self.paused_at: float | None = None
        self.paused_accum = 0.0
        self._lock = asyncio.Lock()
        self._skip_requested = False
        self._stop_requested = False
        self._idle_task: asyncio.Task[None] | None = None

    def elapsed(self) -> float:
        if self.started_at is None:
            return 0.0
        end = self.paused_at if self.paused_at is not None else time.monotonic()
        return max(0.0, end - self.started_at - self.paused_accum)

    def _mark_start(self) -> None:
        self.started_at = time.monotonic()
        self.paused_at = None
        self.paused_accum = 0.0

    def _cancel_idle(self) -> None:
        if self._idle_task and not self._idle_task.done():
            self._idle_task.cancel()
        self._idle_task = None

    def _schedule_idle(self) -> None:
        self._cancel_idle()

        async def wait_then_leave() -> None:
            try:
                await asyncio.sleep(IDLE_SECONDS)
            except asyncio.CancelledError:
                return
            voice = self.voice
            if voice and voice.is_connected() and not voice.is_playing() and self.current is None:
                await voice.disconnect()
                async with self._lock:
                    if self.voice is voice:
                        self.voice = None

        self._idle_task = asyncio.create_task(wait_then_leave())

    async def connect(self, member: discord.Member) -> None:
        if member.voice is None or member.voice.channel is None:
            raise UserError("Join a voice channel first, then try again.")
        channel = member.voice.channel
        if not isinstance(channel, discord.abc.Connectable):
            raise UserError("Join a normal voice channel, then try again.")
        me = member.guild.me
        if me is not None:
            perms = channel.permissions_for(me)
            if not perms.connect or not perms.speak:
                raise UserError("I need Connect and Speak permission in that voice channel.")
        existing = member.guild.voice_client
        if isinstance(existing, discord.VoiceClient) and existing.is_connected():
            if existing.channel and existing.channel.id != channel.id:
                if existing.is_playing() or existing.is_paused():
                    raise UserError("I'm already playing music in a different voice channel.")
                await existing.move_to(channel)
            async with self._lock:
                self.voice = existing
            return
        try:
            joined = await channel.connect(self_deaf=True)
        except discord.ClientException as exc:
            fallback = member.guild.voice_client
            if not isinstance(fallback, discord.VoiceClient):
                raise UserError("I couldn't join the voice channel.") from exc
            joined = fallback
        async with self._lock:
            self.voice = joined

    def _play_locked(self, track: Track) -> None:
        voice = self.voice
        if voice is None or not voice.is_connected():
            raise UserError("I lost the voice connection. Run /play again from your voice channel.")
        self._cancel_idle()
        self.current = track
        self._mark_start()
        try:
            source = discord.PCMVolumeTransformer(
                discord.FFmpegPCMAudio(track.stream_url, before_options=FFMPEG_BEFORE, options=FFMPEG_OPTIONS),
                volume=self.volume,
            )
        except discord.ClientException as exc:
            self.current = None
            raise UserError("FFmpeg is missing. Install it, restart me, and try /play again.") from exc

        def after(error: Exception | None) -> None:
            asyncio.run_coroutine_threadsafe(self._on_track_done(error), self.bot.loop)

        try:
            voice.play(source, after=after)
        except discord.ClientException as exc:
            self.current = None
            raise UserError("I couldn't start playback. Use /stop, then /play again.") from exc

    async def enqueue(self, member: discord.Member, track: Track) -> str:
        await self.connect(member)
        async with self._lock:
            voice = self.voice
            active = (
                self.current is not None
                and voice is not None
                and (voice.is_playing() or voice.is_paused())
            )
            if active:
                self.queue.append(track)
                return "queued"
            self._play_locked(track)
            return "playing"

    def remember_channel(self, channel_id: int | None) -> None:
        self.text_channel_id = channel_id

    async def _announce(self, message: str) -> None:
        if self.text_channel_id is None:
            return
        channel = self.bot.get_channel(self.text_channel_id)
        if channel is None or not isinstance(channel, discord.abc.Messageable):
            return
        try:
            from bot.ui.embeds import error_embed

            await channel.send(embed=error_embed(message))
        except discord.HTTPException:
            log.warning("could not post a playback notice")

    async def _on_track_done(self, error: Exception | None) -> None:
        notice: str | None = None
        async with self._lock:
            if self._stop_requested:
                self._stop_requested = False
                self.current = None
                return
            finished = self.current
            natural = not self._skip_requested
            self._skip_requested = False
            if error is not None:
                log.error("playback error", exc_info=error)
                text = str(error).lower()
                if "ffmpeg" in text or "not found" in text:
                    self.queue.clear()
                    self.current = None
                    notice = "FFmpeg is missing. Install it, restart me, and try /play again."
                    self._schedule_idle()
                else:
                    notice = (
                        f"“{finished.title}” stopped early. Skipping."
                        if finished
                        else "That song stopped early. Skipping."
                    )
                    self.current = None
                    self._start_next_locked()
            else:
                if natural and self.loop is LoopMode.SONG and finished is not None:
                    try:
                        self._play_locked(finished)
                    except UserError as exc:
                        log.warning("could not replay track: %s", exc)
                        self.current = None
                        notice = str(exc)
                        self._schedule_idle()
                else:
                    if finished is not None and self.loop is LoopMode.QUEUE:
                        self.queue.append(finished)
                    self.current = None
                    self._start_next_locked()
        if notice:
            await self._announce(notice)

    def _start_next_locked(self) -> None:
        if not self.queue:
            self.current = None
            self._schedule_idle()
            return
        nxt = self.queue.pop(0)
        try:
            self._play_locked(nxt)
        except UserError as exc:
            log.warning("could not start next track: %s", exc)
            self.current = None
            self._schedule_idle()

    async def pause(self) -> Track:
        async with self._lock:
            voice = self.voice
            if voice is None or not voice.is_playing() or self.current is None:
                if voice is not None and voice.is_paused():
                    raise UserError("Already paused. Use /resume.")
                raise UserError("Nothing is playing.")
            voice.pause()
            self.paused_at = time.monotonic()
            return self.current

    async def resume(self) -> Track:
        async with self._lock:
            voice = self.voice
            if voice is None or not voice.is_paused() or self.current is None:
                raise UserError("Nothing is paused.")
            if self.paused_at is not None:
                self.paused_accum += time.monotonic() - self.paused_at
                self.paused_at = None
            voice.resume()
            return self.current

    async def skip(self) -> Track | None:
        async with self._lock:
            voice = self.voice
            if voice is None or self.current is None or not (voice.is_playing() or voice.is_paused()):
                raise UserError("Nothing is playing.")
            self._skip_requested = True
            upcoming = self.queue[0] if self.queue else None
            voice.stop()
            return upcoming

    async def stop(self) -> None:
        async with self._lock:
            self.queue.clear()
            self._stop_requested = True
            self.current = None
            voice = self.voice
            self._cancel_idle()
        if voice is not None:
            if voice.is_playing() or voice.is_paused():
                voice.stop()
            if voice.is_connected():
                await voice.disconnect()
        async with self._lock:
            self.voice = None
            self._stop_requested = False

    async def set_volume(self, level: int) -> int:
        async with self._lock:
            self.volume = max(0.01, min(1.0, level / 100))
            voice = self.voice
            if voice is not None and isinstance(voice.source, discord.PCMVolumeTransformer):
                voice.source.volume = self.volume
            return level

    async def cycle_loop(self, mode: str | None) -> LoopMode:
        async with self._lock:
            if mode is None:
                order = [LoopMode.OFF, LoopMode.SONG, LoopMode.QUEUE]
                self.loop = order[(order.index(self.loop) + 1) % len(order)]
            else:
                self.loop = LoopMode(mode)
            return self.loop
