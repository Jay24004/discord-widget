import asyncio
import base64
import math
import time
from datetime import datetime, timedelta, timezone
from aiohttp import ClientSession, ClientTimeout
from config import SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET
import db.queries as queries
from services.rate_limiter import rate_limiter


# Spotify applies quotas per endpoint group, so each group gets its own cooldown.
# Sharing one meant a player 429 also blocked search, which was still working.
PLAYER = "spotify_player"  # reading playback state and the queue
CONTROL = "spotify_control"  # play / pause / skip
HISTORY = "spotify_history"  # recently played
SEARCH = "spotify_search"
CATALOG = "spotify_catalog"  # artists, top tracks
AUTH = "spotify_auth"

REQUEST_TIMEOUT = ClientTimeout(total=10)


class SpotifyError(Exception):
    """A failed Spotify request, with a message that is safe to show to users."""

    def __init__(self, message: str, status: int = 502, retry_after: int | None = None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def _format_wait(seconds: float) -> str:
    if seconds < 60:
        return f"{max(1, math.ceil(seconds))} sec"
    minutes = math.ceil(seconds / 60)
    return f"{minutes} min" if minutes < 120 else f"{math.ceil(minutes / 60)} hours"


def _limited_message(service: str) -> str:
    return f"Spotify is limiting requests. Try again in {_format_wait(rate_limiter.get_wait_time(service))}."


def _limited_result(service: str) -> dict:
    return {"status": "error", "message": _limited_message(service)}


def _log_auth(message: str):
    print(f"[AUTH] {message}")


async def _handle_rate_limit(resp, service: str) -> bool:
    """Checks if response is 429 Rate Limited and records cooldown."""
    if resp.status == 429:
        retry_after = resp.headers.get("Retry-After", resp.headers.get("retry-after"))
        if not retry_after:
            try:
                data = await resp.json()
                retry_after = data.get("retry_after")
            except Exception:
                pass
        if not retry_after:
            retry_after = 30
        rate_limiter.record_limit(service, float(retry_after))
        return True
    return False


async def exchange_code(code: str, redirect_uri: str) -> dict:
    """Exchanges an authorization code for Spotify access and refresh tokens."""
    token_url = "https://accounts.spotify.com/api/token"
    _log_auth("Spotify token exchange requested")
    auth_bytes = f"{SPOTIFY_CLIENT_ID}:{SPOTIFY_CLIENT_SECRET}".encode("utf-8")
    auth_header = base64.b64encode(auth_bytes).decode("utf-8")
    headers = {
        "Authorization": f"Basic {auth_header}",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
    }

    async with ClientSession() as session:
        async with session.post(token_url, data=data, headers=headers) as resp:
            if resp.status != 200:
                resp_text = await resp.text()
                raise Exception(
                    f"Failed to fetch Spotify access token (HTTP {resp.status}): {resp_text}"
                )
            _log_auth("Spotify token exchange succeeded")
            return await resp.json()


async def fetch_profile(access_token: str) -> dict:
    """Fetches the authenticated user's Spotify profile."""
    profile_url = "https://api.spotify.com/v1/me"
    _log_auth("Spotify profile request started")
    headers = {"Authorization": f"Bearer {access_token}"}

    async with ClientSession() as session:
        async with session.get(profile_url, headers=headers) as resp:
            if resp.status != 200:
                resp_text = await resp.text()
                raise Exception(
                    f"Failed to fetch Spotify profile (HTTP {resp.status}): {resp_text}"
                )
            data = await resp.json()
            _log_auth(
                f"Spotify profile request succeeded: id={data.get('id')}, "
                f"name={data.get('display_name')!r}, product={data.get('product')!r}"
            )
            return data


def is_premium_profile(profile: dict) -> bool:
    """Returns True for Premium/Student/Duo/Family plans (and when Spotify omits 'product' in dev mode)."""
    product = (profile.get("product") or "").strip().lower()
    return product not in ("free", "open")


async def refresh_access_token(refresh_token: str) -> dict:
    """Refreshes a Spotify access token."""
    token_url = "https://accounts.spotify.com/api/token"
    _log_auth("Spotify token refresh requested")
    auth_bytes = f"{SPOTIFY_CLIENT_ID}:{SPOTIFY_CLIENT_SECRET}".encode("utf-8")
    auth_header = base64.b64encode(auth_bytes).decode("utf-8")
    headers = {
        "Authorization": f"Basic {auth_header}",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    data = {"grant_type": "refresh_token", "refresh_token": refresh_token}

    async with ClientSession() as session:
        async with session.post(token_url, data=data, headers=headers) as resp:
            if await _handle_rate_limit(resp, AUTH):
                raise Exception("Spotify token refresh failed: Rate limited (HTTP 429)")
            if resp.status != 200:
                resp_text = await resp.text()
                raise Exception(
                    f"Spotify token refresh failed (HTTP {resp.status}): {resp_text}"
                )
            _log_auth("Spotify token refresh succeeded")
            return await resp.json()


async def get_valid_token(db_pool, user_uuid: str) -> str | None:
    """Retrieves a valid Spotify access token, refreshing automatically if expired."""
    info = await queries.get_account_token_info(db_pool, user_uuid, "spotify")
    if not info:
        return None

    access_token = info["access_token"]
    expires_at = info["expires_at"]
    refresh_token = info["refresh_token"]
    account_id = info["id"]

    now = datetime.now(timezone.utc)
    if expires_at and now >= expires_at - timedelta(seconds=30):
        if refresh_token:
            print("Spotify token expired. Refreshing automatically...")
            try:
                res = await refresh_access_token(refresh_token)
                new_access = res.get("access_token")
                new_refresh = res.get("refresh_token") or refresh_token
                new_expires = datetime.now(timezone.utc) + timedelta(
                    seconds=res.get("expires_in", 3600)
                )

                await queries.update_oauth_tokens(
                    db_pool, account_id, new_access, new_refresh, new_expires
                )
                return new_access
            except Exception as e:
                print(f"Error auto-refreshing Spotify token: {e}")
                return None
        return None
    return access_token


# Last known player state per access token. The tracker, the dashboard and every room
# viewer read this copy, so Spotify traffic does not grow with the number of open tabs.
_players: dict[str, dict] = {}

PLAYBACK_MAX_AGE = 8  # the background tracker refreshes this every ~5s while running
QUEUE_MAX_AGE = 30  # also refreshed on track change and after play / skip

# Spotify enforces a daily quota on player reads. Polling every 5s around the clock used it up
# in about 17 hours (~12,000 reads), so poll slowly once nothing has played for a minute.
IDLE_AFTER = 60
IDLE_PLAYBACK_MAX_AGE = 30
IDLE_QUEUE_MAX_AGE = 120


def _player(access_token: str) -> dict:
    now = time.time()
    for token in [t for t, p in _players.items() if now - p["used_at"] > 7200]:
        del _players[token]
    player = _players.setdefault(
        access_token,
        {
            "lock": asyncio.Lock(),
            "playback": None,
            "playback_at": 0.0,  # when playback was last read successfully
            "playback_checked": 0.0,  # when it was last attempted
            "queue": [],
            "queue_at": 0.0,
            "queue_checked": 0.0,
            "queue_track": None,
            "active_at": now,  # when music was last seen playing (or playback was controlled)
        },
    )
    player["used_at"] = now
    return player


def invalidate_player(access_token: str):
    """Makes the next read go to Spotify, e.g. after a skip."""
    player = _player(access_token)
    player["playback_checked"] = player["queue_checked"] = 0.0
    player["active_at"] = time.time()


def _is_idle(player: dict) -> bool:
    return time.time() - player["active_at"] > IDLE_AFTER


def should_poll(access_token: str) -> bool:
    """Whether the tracker should read playback now: every cycle, or every 30s while idle."""
    player = _player(access_token)
    return not _is_idle(player) or time.time() - player["playback_checked"] >= IDLE_PLAYBACK_MAX_AGE


def _track_id(playback: dict | None) -> str | None:
    return ((playback or {}).get("item") or {}).get("id")


def _live_playback(player: dict) -> dict | None:
    """Cached playback with progress advanced to now; None once it can't be trusted."""
    playback = player["playback"]
    if not playback or not playback.get("is_playing"):
        return playback
    age = time.time() - player["playback_at"]
    progress = (playback.get("progress_ms") or 0) + int(age * 1000)
    duration = (playback.get("item") or {}).get("duration_ms") or 0
    if progress > duration:
        if age > 20:
            return None
        progress = duration
    return {**playback, "progress_ms": progress}


async def fetch_currently_playing(access_token: str) -> dict | None:
    """Reads live playback state from Spotify and updates the shared copy."""
    if rate_limiter.is_limited(PLAYER):
        return None
    player = _player(access_token)
    player["playback_checked"] = time.time()
    headers = {"Authorization": f"Bearer {access_token}"}
    async with ClientSession(timeout=REQUEST_TIMEOUT) as session:
        try:
            async with session.get(
                "https://api.spotify.com/v1/me/player/currently-playing",
                headers=headers,
            ) as resp:
                if await _handle_rate_limit(resp, PLAYER):
                    return None
                if resp.status in (200, 204):
                    player["playback"] = await resp.json() if resp.status == 200 else None
                    player["playback_at"] = time.time()
                    if player["playback"] and player["playback"].get("is_playing"):
                        player["active_at"] = time.time()
                    return player["playback"]
                print(f"Spotify currently-playing failed (HTTP {resp.status}): {(await resp.text())[:200]}")
        except Exception as e:
            print(f"Error fetching currently playing: {e!r}")
    return None


async def get_playback(access_token: str) -> dict | None:
    """Playback state from the shared copy, refreshed only when it is stale."""
    player = _player(access_token)
    async with player["lock"]:
        max_age = IDLE_PLAYBACK_MAX_AGE if _is_idle(player) else PLAYBACK_MAX_AGE
        if time.time() - player["playback_checked"] > max_age:
            await fetch_currently_playing(access_token)
    return _live_playback(player)


def player_notice() -> str | None:
    """User-facing explanation while Spotify is refusing playback reads."""
    if not rate_limiter.is_limited(PLAYER):
        return None
    wait = _format_wait(rate_limiter.get_wait_time(PLAYER))
    return f"Spotify is limiting playback updates. Live playback and its queue resume in {wait}."


async def get_player_state(access_token: str) -> dict:
    """Returns {"playback", "queue", "notice"}; notice explains missing or stale data."""
    playback = await get_playback(access_token)
    player = _player(access_token)
    track_id = _track_id(playback)

    async with player["lock"]:
        now = time.time()
        track_changed = track_id is not None and track_id != player["queue_track"]
        max_age = IDLE_QUEUE_MAX_AGE if _is_idle(player) else QUEUE_MAX_AGE
        if track_changed or now - player["queue_checked"] > max_age:
            await _refresh_queue(access_token, player, track_id)

    notice = player_notice()
    if not notice and (
        player["playback_at"] < player["playback_checked"] - 1
        or player["queue_at"] < player["queue_checked"] - 1
    ):
        notice = "Spotify isn't responding, so playback details may be out of date."
    return {"playback": playback, "queue": player["queue"], "notice": notice}


def _parse_artist(artist: dict) -> dict:
    images = artist.get("images") or []
    # Prefer a mid-size image (~320px) to keep widget payloads light
    image = None
    if images:
        image = (images[1] if len(images) > 1 else images[0]).get("url")
    return {"image_url": image, "genres": artist.get("genres") or []}


async def fetch_artist(access_token: str, artist_id: str) -> tuple[str, dict | None]:
    """Looks up one artist's image and genres.

    Returns (status, details): ("ok", {"image_url", "genres"}), ("not_found", None),
    ("rate_limited", None) on HTTP 429, or ("error", None).
    """
    headers = {"Authorization": f"Bearer {access_token}"}
    async with ClientSession() as session:
        try:
            async with session.get(
                f"https://api.spotify.com/v1/artists/{artist_id}", headers=headers
            ) as resp:
                if await _handle_rate_limit(resp, CATALOG):
                    return "rate_limited", None
                if resp.status == 200:
                    return "ok", _parse_artist(await resp.json())
                if resp.status in (400, 404):
                    return "not_found", None
                print(f"[CACHE] Artist {artist_id} lookup failed (HTTP {resp.status}): {(await resp.text())[:200]}")
        except Exception as e:
            print(f"[CACHE] Error fetching artist {artist_id}: {e}")
    return "error", None


async def fetch_top_tracks(access_token: str, limit: int = 5) -> dict | None:
    """Fetches Spotify top tracks of all time."""
    if rate_limiter.is_limited(CATALOG):
        return None
    headers = {"Authorization": f"Bearer {access_token}"}
    async with ClientSession() as session:
        try:
            async with session.get(
                f"https://api.spotify.com/v1/me/top/tracks?limit={limit}",
                headers=headers,
            ) as resp:
                if await _handle_rate_limit(resp, CATALOG):
                    return None
                if resp.status == 200:
                    return await resp.json()
        except Exception as e:
            print(f"Error fetching top tracks: {e}")
    return None


async def fetch_recently_played(access_token: str, limit: int = 5) -> dict | None:
    """Fetches Spotify recently played tracks."""
    if rate_limiter.is_limited(HISTORY):
        return None
    headers = {"Authorization": f"Bearer {access_token}"}
    async with ClientSession() as session:
        try:
            async with session.get(
                f"https://api.spotify.com/v1/me/player/recently-played?limit={limit}",
                headers=headers,
            ) as resp:
                if await _handle_rate_limit(resp, HISTORY):
                    return None
                if resp.status == 200:
                    return await resp.json()
        except Exception as e:
            print(f"Error fetching recently played: {e}")
    return None


async def toggle_playback(access_token: str) -> dict:
    """Toggles play/pause on the active Spotify player."""
    for service in (PLAYER, CONTROL):
        if rate_limiter.is_limited(service):
            return _limited_result(service)
    headers = {"Authorization": f"Bearer {access_token}"}
    async with ClientSession() as session:
        async with session.get(
            "https://api.spotify.com/v1/me/player", headers=headers
        ) as resp:
            if await _handle_rate_limit(resp, PLAYER):
                return _limited_result(PLAYER)
            if resp.status == 204 or resp.status == 404:
                return {
                    "status": "error",
                    "message": "No active device found on Spotify.",
                }
            if resp.status != 200:
                return {
                    "status": "error",
                    "message": f"Could not check playback state (HTTP {resp.status})",
                }
            data = await resp.json()
            is_playing = data.get("is_playing", False)

        target_url = (
            "https://api.spotify.com/v1/me/player/pause"
            if is_playing
            else "https://api.spotify.com/v1/me/player/play"
        )
        async with session.put(target_url, headers=headers) as action_resp:
            if await _handle_rate_limit(action_resp, CONTROL):
                return _limited_result(CONTROL)
            if action_resp.status in [200, 204]:
                invalidate_player(access_token)
                return {"status": "success", "is_playing": not is_playing}
            err_text = await action_resp.text()
            return {
                "status": "error",
                "message": f"Spotify API error: {action_resp.status} - {err_text}",
            }


def _parse_track(track: dict) -> dict:
    """Normalizes a track, or a podcast episode (which has a show instead of artists)."""
    images = (track.get("album") or {}).get("images") or track.get("images") or []
    artists = ", ".join(a.get("name") or "" for a in track.get("artists") or [])
    return {
        "id": track.get("id"),
        "uri": track.get("uri"),
        "name": track.get("name") or "Unknown Track",
        "artists": artists or (track.get("show") or {}).get("name") or "",
        "album_cover": (images[1] if len(images) > 1 else images[0]).get("url") if images else "",
        "duration_ms": track.get("duration_ms") or 0,
    }


async def search_tracks(access_token: str, query: str, limit: int = 10) -> list[dict]:
    """Searches Spotify tracks. Raises SpotifyError so failures never look like "no results"."""
    if not query or not query.strip():
        return []
    if rate_limiter.is_limited(SEARCH):
        raise SpotifyError(_limited_message(SEARCH), 429, math.ceil(rate_limiter.get_wait_time(SEARCH)))
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"q": query.strip(), "type": "track", "limit": str(limit)}
    try:
        async with ClientSession(timeout=REQUEST_TIMEOUT) as session:
            async with session.get(
                "https://api.spotify.com/v1/search", headers=headers, params=params
            ) as resp:
                if await _handle_rate_limit(resp, SEARCH):
                    raise SpotifyError(_limited_message(SEARCH), 429, math.ceil(rate_limiter.get_wait_time(SEARCH)))
                if resp.status != 200:
                    print(f"Spotify search failed (HTTP {resp.status}): {(await resp.text())[:200]}")
                    raise SpotifyError(f"Spotify search failed (HTTP {resp.status}). Try again in a moment.")
                data = await resp.json()
    except SpotifyError:
        raise
    except Exception as e:
        print(f"Error searching Spotify tracks: {e!r}")
        raise SpotifyError("Could not reach Spotify. Try again in a moment.") from e
    return [_parse_track(t) for t in (data.get("tracks") or {}).get("items") or [] if t]


async def play_track_uri(access_token: str, track_uri: str) -> dict:
    """Starts playback of a specific Spotify track URI on the active device."""
    return await start_playback(access_token, {"uris": [track_uri]})


async def enable_shuffle(access_token: str):
    """Turns shuffle on. Best effort: music should still start if this fails."""
    if rate_limiter.is_limited(CONTROL):
        return
    headers = {"Authorization": f"Bearer {access_token}"}
    try:
        async with ClientSession(timeout=REQUEST_TIMEOUT) as session:
            async with session.put(
                "https://api.spotify.com/v1/me/player/shuffle?state=true", headers=headers
            ) as resp:
                if not await _handle_rate_limit(resp, CONTROL) and resp.status not in (200, 204):
                    print(f"Could not enable shuffle (HTTP {resp.status})")
    except Exception as e:
        print(f"Error enabling shuffle: {e!r}")


async def start_playback(access_token: str, body: dict) -> dict:
    """Starts playback of {"uris": [...]} or {"context_uri": ...} on the active device."""
    if rate_limiter.is_limited(CONTROL):
        return _limited_result(CONTROL)
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    async with ClientSession() as session:
        try:
            async with session.put(
                "https://api.spotify.com/v1/me/player/play",
                headers=headers,
                json=body,
            ) as resp:
                if await _handle_rate_limit(resp, CONTROL):
                    return _limited_result(CONTROL)
                if resp.status in (200, 204):
                    invalidate_player(access_token)
                    return {"status": "success"}
                err_text = await resp.text()
                if resp.status == 404:
                    return {"status": "error", "message": "No active Spotify device found. Open Spotify on a device first."}
                return {"status": "error", "message": f"Spotify API error: {resp.status} - {err_text}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}


async def _refresh_queue(access_token: str, player: dict, track_id: str | None, limit: int = 15):
    """Reads the upcoming Spotify queue into the shared copy, keeping the old one on failure."""
    if rate_limiter.is_limited(PLAYER):
        return
    player["queue_checked"] = time.time()
    player["queue_track"] = track_id
    headers = {"Authorization": f"Bearer {access_token}"}
    async with ClientSession(timeout=REQUEST_TIMEOUT) as session:
        try:
            async with session.get(
                "https://api.spotify.com/v1/me/player/queue", headers=headers
            ) as resp:
                if await _handle_rate_limit(resp, PLAYER):
                    return
                if resp.status not in (200, 204):
                    print(f"Spotify queue failed (HTTP {resp.status}): {(await resp.text())[:200]}")
                    return
                data = await resp.json() if resp.status == 200 else {}
                player["queue"] = [_parse_track(t) for t in data.get("queue") or [] if t][:limit]
                player["queue_at"] = time.time()
        except Exception as e:
            print(f"Error fetching Spotify queue: {e!r}")


async def skip_to_next(access_token: str) -> dict:
    """Skips to the next track on the user's active Spotify player."""
    if rate_limiter.is_limited(CONTROL):
        return _limited_result(CONTROL)
    headers = {"Authorization": f"Bearer {access_token}"}
    async with ClientSession() as session:
        try:
            async with session.post(
                "https://api.spotify.com/v1/me/player/next", headers=headers
            ) as resp:
                if await _handle_rate_limit(resp, CONTROL):
                    return _limited_result(CONTROL)
                if resp.status in (200, 204):
                    invalidate_player(access_token)
                    return {"status": "success"}
                err_text = await resp.text()
                return {"status": "error", "message": f"Spotify API error: {resp.status} - {err_text}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
