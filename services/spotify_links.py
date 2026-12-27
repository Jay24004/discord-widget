"""Turns pasted Spotify links (songs, playlists, albums) into tracks."""
import re

from aiohttp import ClientSession

from services.rate_limiter import rate_limiter
import services.spotify as spotify

LINKS = "spotify_links"  # own cooldown, see the groups in services/spotify.py
MAX_LINKS = 20
MAX_TRACKS = 100  # also the largest playlist page Spotify returns

# Ids are always 22 characters, so links still split correctly when pasted without spaces
_LINK = re.compile(
    r"(?:open\.spotify\.com/(?:intl-[a-z-]+/)?|spotify:)(track|playlist|album)[/:]([A-Za-z0-9]{22})", re.I
)
_LOOKS_LIKE_LINK = re.compile(r"spotify\.com/|spotify\.link/|spotify:[a-z]+:", re.I)


def parse_links(text: str) -> list[tuple[str, str]] | None:
    """Returns [(kind, id)], or None if the text is an ordinary search."""
    links = list(dict.fromkeys((kind.lower(), id_) for kind, id_ in _LINK.findall(text)))
    if links:
        return links[:MAX_LINKS]
    if _LOOKS_LIKE_LINK.search(text):
        raise spotify.SpotifyError(
            "That link can't be added. Paste a full open.spotify.com link to a song, playlist or album.", 400
        )
    return None


async def _get(session, path: str, kind: str) -> dict:
    if rate_limiter.is_limited(LINKS):
        raise spotify.SpotifyError(spotify._limited_message(LINKS), 429)
    async with session.get(f"https://api.spotify.com/v1/{path}") as resp:
        if await spotify._handle_rate_limit(resp, LINKS):
            raise spotify.SpotifyError(spotify._limited_message(LINKS), 429)
        if resp.status == 200:
            return await resp.json()
        print(f"Spotify link lookup {path} failed (HTTP {resp.status}): {(await resp.text())[:200]}")
        if resp.status in (400, 403, 404):
            hint = " Private and Spotify-made playlists can't be read." if kind == "playlist" else ""
            raise spotify.SpotifyError(f"Spotify won't share that {kind}.{hint}", 404)
        raise spotify.SpotifyError(f"Spotify link lookup failed (HTTP {resp.status}). Try again in a moment.")


async def _load(session, kind: str, id_: str) -> tuple[str | None, int, list[dict]]:
    """Returns (collection name, total songs, raw tracks)."""
    if kind == "track":
        return None, 1, [await _get(session, f"tracks/{id_}", "song")]
    if kind == "album":
        album = await _get(session, f"albums/{id_}", kind)
        items = (album.get("tracks") or {}).get("items") or []
        # Album tracks come without artwork
        tracks = [{**t, "album": {"images": album.get("images")}} for t in items if t]
        return album.get("name"), album.get("total_tracks") or len(tracks), tracks
    playlist = await _get(session, f"playlists/{id_}", kind)
    page = await _get(session, f"playlists/{id_}/items?limit={MAX_TRACKS}", kind)
    tracks = [(i or {}).get("item") for i in page.get("items") or []]
    # Local files have no id and podcasts aren't songs: neither can be queued
    tracks = [t for t in tracks if t and t.get("id") and t.get("type", "track") == "track"]
    return playlist.get("name"), page.get("total") or len(tracks), tracks


async def load_links(access_token: str, links: list[tuple[str, str]]) -> dict:
    """Returns {"tracks", "name", "total"} for the links. Raises SpotifyError."""
    tracks, names, total = [], [], 0
    headers = {"Authorization": f"Bearer {access_token}"}
    try:
        async with ClientSession(headers=headers, timeout=spotify.REQUEST_TIMEOUT) as session:
            for kind, id_ in links:
                name, count, found = await _load(session, kind, id_)
                total += count
                tracks += [spotify._parse_track(t) for t in found]
                if name:
                    names.append(name)
                if len(tracks) >= MAX_TRACKS:
                    break
    except spotify.SpotifyError:
        raise
    except Exception as e:
        print(f"Error loading Spotify links: {e!r}")
        raise spotify.SpotifyError("Could not reach Spotify. Try again in a moment.") from e
    return {"tracks": tracks[:MAX_TRACKS], "name": ", ".join(names) or None, "total": total}
