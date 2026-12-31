from __future__ import annotations

import logging
from dataclasses import dataclass
from urllib.parse import quote, urlparse

import aiohttp

from bot.errors import UserError
from bot.player.featured import match_shelf
from bot.player.parse import (
    AUDIO_EXTENSIONS,
    host_blocked,
    humanize_filename,
    kid_safe,
    parse_duration,
    query_tokens,
)

log = logging.getLogger(__name__)

USER_AGENT = "RelayMusicBot/1.0 (educational; archive.org netlabels)"
PRIVATE_PREFIXES = (
    "10.",
    "127.",
    "0.",
    "192.168.",
    "169.254.",
)


@dataclass(slots=True)
class FoundTrack:
    title: str
    artist: str
    stream_url: str
    page_url: str
    art_url: str | None
    duration: int | None


def _public_http_url(raw: str) -> str:
    trimmed = raw.strip()
    parsed = urlparse(trimmed)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise UserError("Paste a normal http or https link to an audio file.")
    host = parsed.hostname.lower().rstrip(".")
    if host in {"localhost", "0.0.0.0", "::1"} or host.endswith(".local") or host.endswith(".internal"):
        raise UserError("That link points at a private address. Relay will not open it.")
    if host.startswith(PRIVATE_PREFIXES) or host.startswith("172."):
        octets = host.split(".")
        if len(octets) == 4 and all(part.isdigit() for part in octets):
            first, second = int(octets[0]), int(octets[1])
            if first == 172 and 16 <= second <= 31:
                raise UserError("That link points at a private address. Relay will not open it.")
            if first in {10, 127, 0} or host.startswith("192.168.") or host.startswith("169.254."):
                raise UserError("That link points at a private address. Relay will not open it.")
    if host_blocked(host):
        raise UserError(
            "That site does not allow bots to play its catalog. Search a song name, or paste a direct audio file you have rights to play."
        )
    return trimmed


def _safe_identifier(identifier: str) -> str:
    cleaned = identifier.strip()
    if not cleaned or len(cleaned) > 120:
        raise UserError("That Archive link doesn't look like a recording.")
    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-")
    if any(char not in allowed for char in cleaned):
        raise UserError("That Archive link doesn't look like a recording.")
    return cleaned


async def _json(session: aiohttp.ClientSession, url: str) -> dict:
    try:
        async with session.get(url, headers={"user-agent": USER_AGENT}, allow_redirects=True) as response:
            if response.status >= 400:
                raise UserError("The music library didn't respond. Try again in a moment.")
            payload = await response.json(content_type=None)
    except UserError:
        raise
    except TimeoutError as exc:
        raise UserError("The music library took too long. Try again.") from exc
    except aiohttp.ClientError as exc:
        log.warning("music lookup failed: %s", exc.__class__.__name__)
        raise UserError("The music library didn't respond. Try again in a moment.") from exc
    if not isinstance(payload, dict):
        raise UserError("The music library sent something Relay could not read.")
    return payload


def _score(text: str, tokens: list[str]) -> int:
    haystack = text.lower()
    return sum(1 for token in tokens if token in haystack)


async def _tracks_for_item(
    session: aiohttp.ClientSession,
    identifier: str,
    query: str,
) -> list[tuple[int, FoundTrack]]:
    safe_id = _safe_identifier(identifier)
    payload = await _json(session, f"https://archive.org/metadata/{safe_id}")
    metadata = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
    album = str(metadata.get("title") or safe_id)
    creator = metadata.get("creator")
    if isinstance(creator, list):
        album_artist = ", ".join(str(part) for part in creator if part) or "Unknown artist"
    else:
        album_artist = str(creator or "Unknown artist")
    tokens = query_tokens(query)
    found: list[tuple[int, FoundTrack]] = []
    files = payload.get("files")
    if not isinstance(files, list):
        return []
    for file in files:
        if not isinstance(file, dict):
            continue
        name = str(file.get("name") or "")
        fmt = str(file.get("format") or "")
        if not name.lower().endswith(".mp3") and "MP3" not in fmt.upper():
            continue
        try:
            size = int(file.get("size") or 0)
        except (TypeError, ValueError):
            size = 0
        if size and (size < 300_000 or size > 30_000_000):
            continue
        raw_title = str(file.get("title") or "").strip() or humanize_filename(name)
        title = humanize_filename(raw_title) if "_" in raw_title else raw_title
        artist = str(file.get("artist") or file.get("creator") or album_artist).strip() or album_artist
        if not kid_safe(title, artist, album):
            continue
        encoded = "/".join(quote(part) for part in name.split("/"))
        track = FoundTrack(
            title=title[:140],
            artist=artist[:140],
            stream_url=f"https://archive.org/download/{safe_id}/{encoded}",
            page_url=f"https://archive.org/details/{safe_id}",
            art_url=f"https://archive.org/services/img/{safe_id}",
            duration=parse_duration(str(file.get("length"))) if file.get("length") is not None else None,
        )
        found.append((_score(f"{title} {artist} {album}", tokens), track))
    found.sort(key=lambda item: item[0], reverse=True)
    return found[:6]


async def _resolve_direct(session: aiohttp.ClientSession, raw: str) -> FoundTrack:
    url = _public_http_url(raw)
    parsed = urlparse(url)
    if parsed.hostname and parsed.hostname.endswith("archive.org") and parsed.path.startswith("/details/"):
        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) < 2:
            raise UserError("That Archive link doesn't look like a recording.")
        tracks = await _tracks_for_item(session, parts[1], "")
        if not tracks:
            raise UserError("That Archive page has no MP3 Relay can play.")
        return tracks[0][1]

    ext_ok = parsed.path.lower().endswith(AUDIO_EXTENSIONS)
    try:
        async with session.get(
            url,
            headers={"user-agent": USER_AGENT, "range": "bytes=0-0"},
            allow_redirects=True,
        ) as response:
            final = str(response.url)
            _public_http_url(final)
            content_type = (response.headers.get("content-type") or "").lower()
            audio_type = content_type.startswith("audio/") or "mpeg" in content_type or "ogg" in content_type
            if response.status >= 400 or (not audio_type and not ext_ok):
                raise UserError(
                    "That link is not a direct audio file. Use an MP3, OGG, WAV, FLAC, or M4A link."
                )
    except UserError:
        raise
    except (aiohttp.ClientError, TimeoutError) as exc:
        raise UserError("Relay could not open that audio link.") from exc

    title = humanize_filename(parsed.path.split("/")[-1] or "Audio link") or "Audio link"
    if not kid_safe(title):
        raise UserError("Try a different song.")
    return FoundTrack(
        title=title[:140],
        artist="Direct link",
        stream_url=url,
        page_url=url,
        art_url=None,
        duration=None,
    )


async def _search_archive(session: aiohttp.ClientSession, query: str) -> list[FoundTrack]:
    tokens = query_tokens(query)
    if not tokens:
        raise UserError("Use letters or numbers, or paste a direct audio link.")
    if not kid_safe(query):
        raise UserError("Try a different song.")
    clauses = " AND ".join(f"(title:({token}) OR creator:({token}))" for token in tokens)
    q = (
        "mediatype:(audio) AND format:(MP3) AND "
        "(collection:(netlabels) OR collection:(opensource_audio)) AND "
        f"{clauses}"
    )
    params = {
        "q": q,
        "rows": "4",
        "page": "1",
        "output": "json",
        "fl[]": ["identifier", "title", "creator"],
    }
    try:
        async with session.get(
            "https://archive.org/advancedsearch.php",
            params=params,
            headers={"user-agent": USER_AGENT},
        ) as response:
            if response.status >= 400:
                raise UserError("The music library didn't respond. Try again in a moment.")
            payload = await response.json(content_type=None)
    except UserError:
        raise
    except (aiohttp.ClientError, TimeoutError) as exc:
        raise UserError("The music library didn't respond. Try again in a moment.") from exc
    docs = payload.get("response", {}).get("docs", []) if isinstance(payload, dict) else []
    ranked: list[tuple[int, FoundTrack]] = []
    if isinstance(docs, list):
        for doc in docs[:4]:
            if not isinstance(doc, dict):
                continue
            identifier = str(doc.get("identifier") or "")
            if not identifier:
                continue
            try:
                ranked.extend(await _tracks_for_item(session, identifier, query))
            except UserError as exc:
                log.info("skipped archive item %s: %s", identifier, exc)
    positive = [item for item in ranked if item[0] > 0]
    chosen = positive or ranked
    chosen.sort(key=lambda item: item[0], reverse=True)
    unique: list[FoundTrack] = []
    seen: set[str] = set()
    for _score_value, track in chosen:
        if track.stream_url in seen:
            continue
        seen.add(track.stream_url)
        unique.append(track)
        if len(unique) == 1:
            break
    if not unique:
        raise UserError(
            "No playable recording found. Try another title, or paste a direct audio link you have rights to play."
        )
    return unique


async def resolve_best(session: aiohttp.ClientSession, query: str) -> FoundTrack:
    trimmed = query.strip()[:180]
    if not trimmed:
        raise UserError("Type a song name or paste an audio link.")
    if trimmed.lower().startswith("http://") or trimmed.lower().startswith("https://"):
        return await _resolve_direct(session, trimmed)
    local = match_shelf(trimmed)
    if local is not None:
        title, artist, stream_url, page_url, art_url, duration = local
        return FoundTrack(title, artist, stream_url, page_url, art_url, duration)
    found = await _search_archive(session, trimmed)
    return found[0]
