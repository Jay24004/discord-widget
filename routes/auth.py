import urllib.parse
from datetime import datetime, timedelta, timezone
from aiohttp import web
from config import (
    DISCORD_ID, DISCORD_REDIRECT_URI, DISCORD_SCOPE,
    SPOTIFY_CLIENT_ID, SPOTIFY_REDIRECT_URI, SPOTIFY_SCOPE
)
from security.session import set_session_cookie, get_session_user, clear_session_cookie
from templates.pages import render_error, render_db_error
import services.discord as discord_service
import services.spotify as spotify_service
import db.queries as queries

async def login_discord(request):
    """Redirects user to Discord OAuth2 Authorization URL."""
    params = {
        "client_id": DISCORD_ID,
        "redirect_uri": DISCORD_REDIRECT_URI,
        "response_type": "code",
        "scope": DISCORD_SCOPE,
        "state": "discord"
    }
    url = f"https://discord.com/api/oauth2/authorize?{urllib.parse.urlencode(params)}"
    raise web.HTTPFound(url)

async def login_spotify(request):
    """Redirects user to Spotify OAuth2 Authorization URL after checking session."""
    user_uuid = get_session_user(request)
    if not user_uuid:
        return web.Response(text=render_error("Please connect your Discord account first before linking Spotify."), content_type="text/html")
        
    params = {
        "client_id": SPOTIFY_CLIENT_ID,
        "response_type": "code",
        "redirect_uri": SPOTIFY_REDIRECT_URI,
        "scope": SPOTIFY_SCOPE,
        "state": "spotify"
    }
    url = f"https://accounts.spotify.com/authorize?{urllib.parse.urlencode(params)}"
    raise web.HTTPFound(url)

async def callback(request):
    """Multiplexed OAuth2 callback handler for Discord and Spotify."""
    code = request.query.get("code")
    state = request.query.get("state", "")
    error = request.query.get("error")
    
    if error:
        return web.Response(text=render_error(f"Authorization denied or failed: {error}"), content_type="text/html")
    if not code:
        return web.Response(text=render_error("No authorization code received from provider."), content_type="text/html")
        
    db_pool = request.app.get('db_pool')
    if not db_pool or isinstance(db_pool, Exception):
        return web.Response(text=render_db_error("Database is offline. Unable to store credentials."), content_type="text/html")

    # --- Discord Callback Flow ---
    if "discord" in state:
        try:
            tokens = await discord_service.exchange_code(code, DISCORD_REDIRECT_URI)
            profile = await discord_service.fetch_profile(tokens["access_token"])
        except Exception as e:
            return web.Response(text=render_error(str(e)), content_type="text/html")
            
        discord_uid = profile.get("id")
        discord_name = profile.get("username")
        avatar_hash = profile.get("avatar")
        avatar_url = f"https://cdn.discordapp.com/avatars/{discord_uid}/{avatar_hash}.png" if avatar_hash else ""
        
        try:
            async with db_pool.acquire() as conn:
                async with conn.transaction():
                    user_uuid = await queries.upsert_user(conn, int(discord_uid))
                    account_uuid = await queries.upsert_oauth_account(conn, user_uuid, "discord", str(discord_uid), discord_name, avatar_url)
                    
                    expires_at = datetime.now(timezone.utc) + timedelta(seconds=tokens.get("expires_in", 3600))
                    await queries.upsert_oauth_tokens(conn, account_uuid, tokens.get("access_token"), tokens.get("refresh_token"), expires_at)
        except Exception as e:
            return web.Response(text=render_error(f"Database error during Discord login: {e}"), content_type="text/html")
            
        response = web.HTTPFound('/')
        set_session_cookie(response, user_uuid)
        return response

    # --- Spotify Callback Flow ---
    elif "spotify" in state:
        user_uuid = get_session_user(request)
        if not user_uuid:
            return web.Response(text=render_error("Session expired or missing. Please log in with Discord first."), content_type="text/html")
            
        try:
            tokens = await spotify_service.exchange_code(code, SPOTIFY_REDIRECT_URI)
            profile = await spotify_service.fetch_profile(tokens["access_token"])
        except Exception as e:
            return web.Response(text=render_error(str(e)), content_type="text/html")
            
        spotify_uid = profile.get("id")
        spotify_name = profile.get("display_name")
        images = profile.get("images", [])
        avatar_url = images[0].get("url") if images else ""
        
        try:
            async with db_pool.acquire() as conn:
                async with conn.transaction():
                    account_uuid = await queries.upsert_oauth_account(conn, user_uuid, "spotify", str(spotify_uid), spotify_name, avatar_url)
                    
                    expires_at = datetime.now(timezone.utc) + timedelta(seconds=tokens.get("expires_in", 3600))
                    await queries.upsert_oauth_tokens(conn, account_uuid, tokens.get("access_token"), tokens.get("refresh_token"), expires_at)
        except Exception as e:
            return web.Response(text=render_error(f"Database error during Spotify login: {e}"), content_type="text/html")
            
        return web.HTTPFound('/')
        
    else:
        return web.Response(text=render_error(f"Unknown state parameter: {state}"), content_type="text/html")

async def logout(request):
    """Clears the session cookie and redirects home."""
    response = web.HTTPFound('/')
    clear_session_cookie(response)
    return response
