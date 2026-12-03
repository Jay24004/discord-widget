import base64
from datetime import datetime, timedelta, timezone
from aiohttp import ClientSession
from config import SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET
import db.queries as queries
from services.rate_limiter import rate_limiter


def _log_auth(message: str):
    print(f"[AUTH] {message}")


async def _handle_rate_limit(resp, service: str = "spotify") -> bool:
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
            _log_auth("Spotify profile request succeeded")
            return await resp.json()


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
            if await _handle_rate_limit(resp, "spotify"):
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


async def fetch_currently_playing(access_token: str) -> dict | None:
    """Fetches Spotify live playback state."""
    if rate_limiter.is_limited("spotify"):
        return None
    headers = {"Authorization": f"Bearer {access_token}"}
    async with ClientSession() as session:
        try:
            async with session.get(
                "https://api.spotify.com/v1/me/player/currently-playing",
                headers=headers,
            ) as resp:
                if await _handle_rate_limit(resp, "spotify"):
                    return None
                if resp.status == 200:
                    return await resp.json()
        except Exception as e:
            print(f"Error fetching currently playing: {e}")
    return None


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
                if await _handle_rate_limit(resp, "spotify"):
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
    if rate_limiter.is_limited("spotify"):
        return None
    headers = {"Authorization": f"Bearer {access_token}"}
    async with ClientSession() as session:
        try:
            async with session.get(
                f"https://api.spotify.com/v1/me/top/tracks?limit={limit}",
                headers=headers,
            ) as resp:
                if await _handle_rate_limit(resp, "spotify"):
                    return None
                if resp.status == 200:
                    return await resp.json()
        except Exception as e:
            print(f"Error fetching top tracks: {e}")
    return None


async def fetch_recently_played(access_token: str, limit: int = 5) -> dict | None:
    """Fetches Spotify recently played tracks."""
    if rate_limiter.is_limited("spotify"):
        return None
    headers = {"Authorization": f"Bearer {access_token}"}
    async with ClientSession() as session:
        try:
            async with session.get(
                f"https://api.spotify.com/v1/me/player/recently-played?limit={limit}",
                headers=headers,
            ) as resp:
                if await _handle_rate_limit(resp, "spotify"):
                    return None
                if resp.status == 200:
                    return await resp.json()
        except Exception as e:
            print(f"Error fetching recently played: {e}")
    return None


async def toggle_playback(access_token: str) -> dict:
    """Toggles play/pause on the active Spotify player."""
    if rate_limiter.is_limited("spotify"):
        return {
            "status": "error",
            "message": f"Spotify API rate-limited. Please wait {rate_limiter.get_wait_time('spotify'):.1f}s.",
        }
    headers = {"Authorization": f"Bearer {access_token}"}
    async with ClientSession() as session:
        async with session.get(
            "https://api.spotify.com/v1/me/player", headers=headers
        ) as resp:
            if await _handle_rate_limit(resp, "spotify"):
                return {
                    "status": "error",
                    "message": "Spotify API rate-limited (HTTP 429).",
                }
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
            if await _handle_rate_limit(action_resp, "spotify"):
                return {
                    "status": "error",
                    "message": "Spotify API rate-limited on toggle action (HTTP 429).",
                }
            if action_resp.status in [200, 204]:
                return {"status": "success", "is_playing": not is_playing}
            err_text = await action_resp.text()
            return {
                "status": "error",
                "message": f"Spotify API error: {action_resp.status} - {err_text}",
            }
