from __future__ import annotations

import logging
from typing import Literal

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands

from bot.errors import UserError
from bot.player.engine import GuildPlayer, Track
from bot.player.sources import resolve_best
from bot.ui.embeds import error_embed, notice_embed, now_playing_embed, queue_embed, queued_embed

log = logging.getLogger(__name__)


async def _send(interaction: discord.Interaction, embed: discord.Embed, *, ephemeral: bool = False) -> None:
    if interaction.response.is_done():
        await interaction.followup.send(embed=embed, ephemeral=ephemeral)
    else:
        await interaction.response.send_message(embed=embed, ephemeral=ephemeral)


def _member(interaction: discord.Interaction) -> discord.Member:
    if interaction.guild is None or not isinstance(interaction.user, discord.Member):
        raise UserError("Use Relay in a server, not in direct messages.")
    return interaction.user


@app_commands.guild_only()
class Music(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.players: dict[int, GuildPlayer] = {}
        self.session: aiohttp.ClientSession | None = None

    async def cog_load(self) -> None:
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20))

    async def cog_unload(self) -> None:
        if self.session is not None and not self.session.closed:
            await self.session.close()

    def player_for(self, guild_id: int) -> GuildPlayer:
        player = self.players.get(guild_id)
        if player is None:
            player = GuildPlayer(self.bot, guild_id)
            self.players[guild_id] = player
        return player

    async def cog_app_command_error(
        self,
        interaction: discord.Interaction,
        error: app_commands.AppCommandError,
    ) -> None:
        original = getattr(error, "original", error)
        if isinstance(original, UserError):
            await _send(interaction, error_embed(str(original)), ephemeral=True)
            return
        log.exception("command failed", exc_info=error)
        try:
            await _send(
                interaction,
                error_embed("Something went wrong. Try again in a moment."),
                ephemeral=True,
            )
        except discord.HTTPException:
            log.warning("could not send an error reply")

    @app_commands.command(name="play", description="Play a free recording or a direct audio link")
    @app_commands.describe(query="Song name, or a direct MP3, OGG, WAV, FLAC, or M4A link")
    async def play(self, interaction: discord.Interaction, query: str) -> None:
        await interaction.response.defer()
        member = _member(interaction)
        assert interaction.guild is not None
        if self.session is None:
            raise UserError("I'm still starting. Try again in a second.")
        found = await resolve_best(self.session, query)
        track = Track(
            title=found.title,
            artist=found.artist,
            stream_url=found.stream_url,
            page_url=found.page_url,
            art_url=found.art_url,
            duration=found.duration,
            requester_id=member.id,
            requester_name=member.display_name,
        )
        player = self.player_for(interaction.guild.id)
        player.remember_channel(interaction.channel_id)
        state = await player.enqueue(member, track)
        if state == "queued":
            await _send(interaction, queued_embed(track, len(player.queue)))
        else:
            await _send(interaction, now_playing_embed(player, heading="Playing"))

    @app_commands.command(name="pause", description="Pause the current song")
    async def pause(self, interaction: discord.Interaction) -> None:
        _member(interaction)
        assert interaction.guild is not None
        track = await self.player_for(interaction.guild.id).pause()
        await _send(interaction, notice_embed("Paused", track.title))

    @app_commands.command(name="resume", description="Resume a paused song")
    async def resume(self, interaction: discord.Interaction) -> None:
        _member(interaction)
        assert interaction.guild is not None
        player = self.player_for(interaction.guild.id)
        await player.resume()
        await _send(interaction, now_playing_embed(player, heading="Resumed"))

    @app_commands.command(name="skip", description="Skip the current song")
    async def skip(self, interaction: discord.Interaction) -> None:
        _member(interaction)
        assert interaction.guild is not None
        player = self.player_for(interaction.guild.id)
        upcoming = await player.skip()
        if upcoming is None and player.loop.value != "queue":
            await _send(interaction, notice_embed("Skipped", "That was the last song."))
        else:
            name = upcoming.title if upcoming is not None else "the next song"
            await _send(interaction, notice_embed("Skipped", f"Up next: {name}"))

    @app_commands.command(name="stop", description="Stop playback, clear the queue, and leave voice")
    async def stop(self, interaction: discord.Interaction) -> None:
        _member(interaction)
        assert interaction.guild is not None
        await self.player_for(interaction.guild.id).stop()
        await _send(interaction, notice_embed("Stopped", "Playback stopped and the queue is clear."))

    @app_commands.command(name="queue", description="Show the songs waiting to play")
    async def queue(self, interaction: discord.Interaction) -> None:
        _member(interaction)
        assert interaction.guild is not None
        await _send(interaction, queue_embed(self.player_for(interaction.guild.id)))

    @app_commands.command(name="volume", description="Set playback volume from 1 to 100")
    @app_commands.describe(level="A number from 1 (quiet) to 100 (full)")
    async def volume(
        self,
        interaction: discord.Interaction,
        level: app_commands.Range[int, 1, 100],
    ) -> None:
        _member(interaction)
        assert interaction.guild is not None
        set_level = await self.player_for(interaction.guild.id).set_volume(level)
        await _send(interaction, notice_embed("Volume", f"Volume set to {set_level}."))

    @app_commands.command(name="loop", description="Cycle looping, or set it to off, song, or queue")
    @app_commands.describe(mode="Leave this empty to cycle between off, song, and queue")
    async def loop(
        self,
        interaction: discord.Interaction,
        mode: Literal["off", "song", "queue"] | None = None,
    ) -> None:
        _member(interaction)
        assert interaction.guild is not None
        player = self.player_for(interaction.guild.id)
        chosen = await player.cycle_loop(mode)
        labels = {"off": "Loop off.", "song": "Looping this song.", "queue": "Looping the whole queue."}
        await _send(interaction, notice_embed("Loop", labels[chosen.value]))

    @app_commands.command(name="nowplaying", description="Show the song that is playing")
    async def nowplaying(self, interaction: discord.Interaction) -> None:
        _member(interaction)
        assert interaction.guild is not None
        await _send(interaction, now_playing_embed(self.player_for(interaction.guild.id)))
