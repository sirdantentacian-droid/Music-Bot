from __future__ import annotations

import re

BLOCKED_HOSTS = (
    "youtube.com",
    "youtu.be",
    "music.youtube.com",
    "spotify.com",
    "music.apple.com",
    "tidal.com",
    "deezer.com",
    "soundcloud.com",
)

AUDIO_EXTENSIONS = (".mp3", ".ogg", ".opus", ".wav", ".flac", ".m4a", ".aac")
SKIP_TOKENS = {"and", "or", "not"}
UNSAFE = re.compile(r"\b(porn|xxx|nsfw|nude|nudes|erotic|stoned|weed|marijuana)\b", re.IGNORECASE)


def parse_duration(value: str | None) -> int | None:
    if value is None:
        return None
    trimmed = value.strip()
    if not trimmed:
        return None
    if ":" in trimmed:
        parts = trimmed.split(":")
        total = 0.0
        for part in parts:
            try:
                number = float(part)
            except ValueError:
                return None
            total = total * 60 + number
        if total <= 0:
            return None
        return int(round(total))
    try:
        seconds = float(trimmed)
    except ValueError:
        return None
    if seconds <= 0:
        return None
    return int(round(seconds))


def format_duration(seconds: int | None) -> str:
    if seconds is None:
        return "?:??"
    whole = max(0, int(seconds))
    hours, rem = divmod(whole, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def query_tokens(query: str) -> list[str]:
    rough = re.sub(r"[^\w\s.'-]", " ", query, flags=re.UNICODE)
    tokens: list[str] = []
    for raw in rough.split():
        token = raw.strip("-.'").lower()
        if not token or token in SKIP_TOKENS:
            continue
        tokens.append(token)
        if len(tokens) == 8:
            break
    return tokens


def kid_safe(*parts: str) -> bool:
    return UNSAFE.search(" ".join(parts)) is None


def host_blocked(hostname: str) -> bool:
    host = hostname.lower().rstrip(".")
    return any(host == blocked or host.endswith("." + blocked) for blocked in BLOCKED_HOSTS)


def humanize_filename(name: str) -> str:
    base = name.split("/")[-1]
    stem = re.sub(r"\.(mp3|ogg|opus|wav|flac|m4a|aac)$", "", base, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", stem.replace("_", " ")).strip()
