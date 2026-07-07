from datetime import datetime, timedelta, timezone
from aiohttp import ClientSession
from config import DISCORD_ID, DISCORD_SECRET
import db.queries as queries

async def exchange_code(code: str, redirect_uri: str) -> dict:
    """Exchanges an authorization code for Discord access and refresh tokens."""
    token_url = "https://discord.com/api/v10/oauth2/token"
    data = {
        "client_id": DISCORD_ID,
        "client_secret": DISCORD_SECRET,
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    
    async with ClientSession() as session:
        async with session.post(token_url, data=data, headers=headers) as resp:
            if resp.status != 200:
                resp_text = await resp.text()
                raise Exception(f"Failed to fetch Discord access token: {resp_text}")
            return await resp.json()

async def fetch_profile(access_token: str) -> dict:
    """Fetches the authenticated user's Discord profile."""
    profile_url = "https://discord.com/api/v10/users/@me"
    headers = {"Authorization": f"Bearer {access_token}"}
    
    async with ClientSession() as session:
        async with session.get(profile_url, headers=headers) as resp:
            if resp.status != 200:
                resp_text = await resp.text()
                raise Exception(f"Failed to fetch Discord profile: {resp_text}")
            return await resp.json()

async def refresh_access_token(refresh_token: str) -> dict:
    """Refreshes a Discord access token."""
    token_url = "https://discord.com/api/v10/oauth2/token"
    data = {
        "client_id": DISCORD_ID,
        "client_secret": DISCORD_SECRET,
        "grant_type": "refresh_token",
        "refresh_token": refresh_token
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    
    async with ClientSession() as session:
        async with session.post(token_url, data=data, headers=headers) as resp:
            if resp.status != 200:
                resp_text = await resp.text()
                raise Exception(f"Discord token refresh failed: {resp_text}")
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
                new_expires = datetime.now(timezone.utc) + timedelta(seconds=res.get("expires_in", 3600))
                
                await queries.update_oauth_tokens(db_pool, account_id, new_access, new_refresh, new_expires)
                return new_access
            except Exception as e:
                print(f"Error auto-refreshing Discord token: {e}")
                return None
        return None
    return access_token
