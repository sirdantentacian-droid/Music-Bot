from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    token: str
    guild_id: int | None


def load_settings() -> Settings:
    """Read secrets from the environment. The token is never logged."""
    load_dotenv()
    token = os.getenv("DISCORD_TOKEN", "").strip()
    if not token or token == "paste-your-token-here":
        raise SystemExit(
            "DISCORD_TOKEN is missing. Copy .env.example to .env and paste the token from the Discord Developer Portal."
        )
    raw_guild = os.getenv("DISCORD_GUILD_ID", "").strip()
    guild_id: int | None = None
    if raw_guild:
        if not raw_guild.isdigit():
            raise SystemExit("DISCORD_GUILD_ID must be the numeric server id, or left blank.")
        guild_id = int(raw_guild)
    return Settings(token=token, guild_id=guild_id)
