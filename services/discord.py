from datetime import datetime, timedelta, timezone
from aiohttp import ClientSession
from config import DISCORD_ID, DISCORD_SECRET, DISCORD_TOKEN
import db.queries as queries
from services.rate_limiter import rate_limiter


def _log_auth(message: str):
    print(f"[AUTH] {message}")


async def _handle_rate_limit(resp, service: str = "discord") -> bool:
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
    """Exchanges an authorization code for Discord access and refresh tokens."""
    token_url = "https://discord.com/api/v10/oauth2/token"
    _log_auth("Discord token exchange requested")
    data = {
        "client_id": DISCORD_ID,
        "client_secret": DISCORD_SECRET,
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}

    async with ClientSession() as session:
        async with session.post(token_url, data=data, headers=headers) as resp:
            if resp.status != 200:
                resp_text = await resp.text()
                raise Exception(
                    f"Failed to fetch Discord access token (HTTP {resp.status}): {resp_text}"
                )
            _log_auth("Discord token exchange succeeded")
            return await resp.json()


async def fetch_profile(access_token: str) -> dict:
    """Fetches the authenticated user's Discord profile."""
    profile_url = "https://discord.com/api/v10/users/@me"
    _log_auth("Discord profile request started")
    headers = {"Authorization": f"Bearer {access_token}"}

    async with ClientSession() as session:
        async with session.get(profile_url, headers=headers) as resp:
            if resp.status != 200:
                resp_text = await resp.text()
                raise Exception(
                    f"Failed to fetch Discord profile (HTTP {resp.status}): {resp_text}"
                )
            _log_auth("Discord profile request succeeded")
            return await resp.json()


async def refresh_access_token(refresh_token: str) -> dict:
    """Refreshes a Discord access token."""
    token_url = "https://discord.com/api/v10/oauth2/token"
    _log_auth("Discord token refresh requested")
    data = {
        "client_id": DISCORD_ID,
        "client_secret": DISCORD_SECRET,
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}

    async with ClientSession() as session:
        async with session.post(token_url, data=data, headers=headers) as resp:
            if await _handle_rate_limit(resp, "discord"):
                raise Exception("Discord token refresh failed: Rate limited (HTTP 429)")
            if resp.status != 200:
                resp_text = await resp.text()
                raise Exception(
                    f"Discord token refresh failed (HTTP {resp.status}): {resp_text}"
                )
            _log_auth("Discord token refresh succeeded")
            return await resp.json()


async def get_valid_token(db_pool, user_uuid: str) -> str | None:
    """Retrieves a valid Discord access token, refreshing automatically if expired."""
    info = await queries.get_account_token_info(db_pool, user_uuid, "discord")
    if not info:
        return None

    access_token = info["access_token"]
    expires_at = info["expires_at"]
    refresh_token = info["refresh_token"]
    account_id = info["id"]

    now = datetime.now(timezone.utc)
    if expires_at and now >= expires_at - timedelta(seconds=30):
        if refresh_token:
            print("Discord token expired. Refreshing automatically...")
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
                print(f"Error auto-refreshing Discord token: {e}")
                return None
        return None
    return access_token


async def update_discord_widget(
    access_token: str, application_id: str, user_id: str, widget_data: dict
) -> bool:
    """Updates the user's Discord Profile Widget (Identity Profile) via PATCH request."""
    if rate_limiter.is_limited("discord_widget"):
        print(
            f"[BG] Discord widget update skipped due to active rate limit ({rate_limiter.get_wait_time('discord_widget'):.1f}s remaining)."
        )
        return False
    url = f"https://discord.com/api/v10/applications/{application_id}/users/{user_id}/identities/0/profile"
    headers = {
        "Authorization": f"Bot {DISCORD_TOKEN}",
        "Content-Type": "application/json",
    }
    async with ClientSession() as session:
        try:
            async with session.patch(url, json=widget_data, headers=headers) as resp:
                if await _handle_rate_limit(resp, "discord_widget"):
                    return False
                if resp.status in [200, 204]:
                    return True
                if resp.status != 404:
                    print(f"[BG] Discord widget update failed (HTTP {resp.status}): {(await resp.text())[:300]}")
                    return False
                # Fallback to v9 API if the v10 endpoint is unavailable
                url_v9 = f"https://discord.com/api/v9/applications/{application_id}/users/{user_id}/identities/0/profile"
                async with session.patch(
                    url_v9, json=widget_data, headers=headers
                ) as resp_v9:
                    if await _handle_rate_limit(resp_v9, "discord_widget"):
                        return False
                    if resp_v9.status in [200, 204]:
                        return True
                    err_v9 = await resp_v9.text()
                    print(
                        f"[BG] Discord widget update failed (v10: {resp.status}, v9: {resp_v9.status}): {err_v9}"
                    )
                    return False
        except Exception as e:
            print(f"[BG] Exception updating Discord widget: {e}")
            return False
