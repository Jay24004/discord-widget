from aiohttp import web
from config import SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, DISCORD_ID, DISCORD_SECRET
from security.session import get_session_user, clear_session_cookie
from templates.pages import render_config_needed, render_db_error, render_login_page
from templates.dashboard import render_dashboard
import services.discord as discord_service
import services.spotify as spotify_service
import db.queries as queries
from routes.auth import callback

async def index(request):
    """Main landing page handler with multiplexed callback forwarding and dashboard rendering."""
    # Check for OAuth callback landing on root '/'
    if "code" in request.query and "state" in request.query:
        return await callback(request)
        
    # Check required environment configuration
    missing = []
    if not SPOTIFY_CLIENT_ID: missing.append("SPOTIFY_CLIENT_ID")
    if not SPOTIFY_CLIENT_SECRET: missing.append("SPOTIFY_CLIENT_SECRET")
    if not DISCORD_ID: missing.append("DISCORD_ID")
    if not DISCORD_SECRET: missing.append("DISCORD_SECRET / DISCORD_TOKEN")
    if missing:
        return web.Response(text=render_config_needed(missing), content_type="text/html")
        
    db_pool = request.app.get('db_pool')
    if isinstance(db_pool, Exception):
        return web.Response(text=render_db_error(f"Failed to connect to database on startup: {db_pool}"), content_type="text/html")
    if not db_pool:
        return web.Response(text=render_db_error("Database connection pool is not initialized."), content_type="text/html")
        
    # Check session
    user_uuid = get_session_user(request)
    if not user_uuid:
        return web.Response(text=render_login_page(), content_type="text/html")
        
    # Fetch Discord account details with auto-refresh
    discord_token = await discord_service.get_valid_token(db_pool, user_uuid)
    discord_account = await queries.get_oauth_account(db_pool, user_uuid, "discord")
    
    if not discord_account or not discord_token:
        response = web.Response(text=render_login_page(), content_type="text/html")
        clear_session_cookie(response)
        return response
        
    # Fetch Spotify account details with auto-refresh
    spotify_token = await spotify_service.get_valid_token(db_pool, user_uuid)
    spotify_account = await queries.get_oauth_account(db_pool, user_uuid, "spotify")
    
    if spotify_account and not spotify_token:
        return web.HTTPFound('/login/spotify')
    
    current_playback = None
    top_tracks = None
    recently_played = None
    db_stats = None
    
    if spotify_account and spotify_token:
        current_playback = await spotify_service.fetch_currently_playing(spotify_token)
        top_tracks = await spotify_service.fetch_top_tracks(spotify_token)
        recently_played = await spotify_service.fetch_recently_played(spotify_token)
        db_stats = await queries.get_spotify_stats(db_pool, spotify_account["id"])
        if db_stats is not None:
            db_stats["current_session_seconds"] = await queries.get_current_session_seconds(db_pool, spotify_account["id"])
        
    html = render_dashboard(
        discord_account=discord_account,
        spotify_account=spotify_account,
        db_stats=db_stats,
        current_playback=current_playback,
        top_tracks=top_tracks,
        recently_played=recently_played
    )
    return web.Response(text=html, content_type="text/html")
