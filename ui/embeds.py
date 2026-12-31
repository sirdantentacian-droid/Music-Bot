from __future__ import annotations

import discord

from bot.player.engine import GuildPlayer, LoopMode, Track
from bot.player.parse import format_duration

ACCENT = 0xE4A15A


def base_embed(title: str, description: str | None = None) -> discord.Embed:
    embed = discord.Embed(title=title[:256], description=description, colour=ACCENT)
    embed.set_footer(text="Relay · free recordings and direct audio links")
    return embed


def error_embed(message: str) -> discord.Embed:
    return base_embed("Something needs attention", message[:4000])


def progress_line(elapsed: float, duration: int | None) -> str:
    shown = format_duration(int(elapsed))
    if not duration or duration <= 0:
        return f"{shown} / ?:??"
    width = 18
    ratio = min(1.0, max(0.0, elapsed / duration))
    filled = int(round(ratio * width))
    bar = "▰" * filled + "▱" * (width - filled)
    return f"{bar}\n{shown} / {format_duration(duration)}"


def loop_label(mode: LoopMode) -> str:
    if mode is LoopMode.SONG:
        return "This song"
    if mode is LoopMode.QUEUE:
        return "Whole queue"
    return "Off"


def now_playing_embed(player: GuildPlayer, *, heading: str = "Now playing") -> discord.Embed:
    track = player.current
    if track is None:
        return base_embed("Now playing", "Nothing is playing. Use /play with a song name.")
    embed = base_embed(heading, track.title)
    if track.page_url:
        embed.url = track.page_url
    embed.add_field(name="Artist", value=track.artist[:1024], inline=True)
    embed.add_field(name="Requested by", value=f"<@{track.requester_id}>", inline=True)
    embed.add_field(name="Length", value=format_duration(track.duration), inline=True)
    embed.add_field(name="Progress", value=progress_line(player.elapsed(), track.duration), inline=False)
    embed.add_field(name="Loop", value=loop_label(player.loop), inline=True)
    embed.add_field(name="Volume", value=str(int(round(player.volume * 100))), inline=True)
    if track.art_url:
        embed.set_thumbnail(url=track.art_url)
    return embed


def queued_embed(track: Track, position: int) -> discord.Embed:
    embed = base_embed("Added to the queue", track.title)
    if track.page_url:
        embed.url = track.page_url
    embed.add_field(name="Artist", value=track.artist[:1024], inline=True)
    embed.add_field(name="Requested by", value=f"<@{track.requester_id}>", inline=True)
    embed.add_field(name="Place in queue", value=str(position), inline=True)
    embed.add_field(name="Length", value=format_duration(track.duration), inline=True)
    if track.art_url:
        embed.set_thumbnail(url=track.art_url)
    return embed


def queue_embed(player: GuildPlayer) -> discord.Embed:
    if player.current is None and not player.queue:
        return base_embed("Queue", "The queue is empty. Use /play to add a song.")
    lines: list[str] = []
    if player.current is not None:
        current = player.current
        lines.append(
            f"**Now** · {current.title} — {format_duration(current.duration)} · <@{current.requester_id}>"
        )
    for index, track in enumerate(player.queue[:10], start=1):
        lines.append(
            f"`{index}.` {track.title} — {format_duration(track.duration)} · <@{track.requester_id}>"
        )
    extra = len(player.queue) - 10
    if extra > 0:
        lines.append(f"…and {extra} more.")
    embed = base_embed("Queue", "\n".join(lines)[:4000])
    embed.add_field(name="Loop", value=loop_label(player.loop), inline=True)
    embed.add_field(name="Waiting", value=str(len(player.queue)), inline=True)
    return embed


def notice_embed(title: str, description: str) -> discord.Embed:
    return base_embed(title, description[:4000])
