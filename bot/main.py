from __future__ import annotations

import logging

import discord
from discord.ext import commands

from bot.cogs.music import Music
from bot.config import load_settings

log = logging.getLogger("relay")


class RelayBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.voice_states = True
        super().__init__(command_prefix=commands.when_mentioned, intents=intents, help_command=None)

    async def setup_hook(self) -> None:
        settings = load_settings()
        await self.add_cog(Music(self))
        if settings.guild_id is not None:
            guild = discord.Object(id=settings.guild_id)
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            log.info("Synced %s commands to guild %s", len(synced), settings.guild_id)
        else:
            synced = await self.tree.sync()
            log.info("Synced %s global commands. Discord may take up to an hour to show them.", len(synced))

    async def on_ready(self) -> None:
        activity = discord.Activity(type=discord.ActivityType.listening, name="the queue · /play")
        await self.change_presence(status=discord.Status.online, activity=activity)
        if self.user is not None:
            log.info("Logged in as %s (%s)", self.user, self.user.id)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = load_settings()
    RelayBot().run(settings.token, log_handler=None)


if __name__ == "__main__":
    main()
