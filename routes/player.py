from aiohttp import web
from security.session import get_session_user
import services.spotify as spotify_service

async def toggle(request):
    """API endpoint to toggle play/pause on the active Spotify player."""
    user_uuid = get_session_user(request)
    if not user_uuid:
        return web.json_response({"status": "error", "message": "Unauthorized. Active session required."}, status=401)
        
    db_pool = request.app.get("db_pool")
    if not db_pool or isinstance(db_pool, Exception):
        return web.json_response({"status": "error", "message": "Database offline or unavailable."}, status=503)
        
    spotify_token = await spotify_service.get_valid_token(db_pool, user_uuid)
    if not spotify_token:
        return web.json_response({"status": "error", "message": "Spotify not connected or token expired."}, status=401)
        
    res = await spotify_service.toggle_playback(spotify_token)
    return web.json_response(res)

async def current(request):
    """API endpoint to fetch live Spotify currently playing state for polling."""
    user_uuid = get_session_user(request)
    if not user_uuid:
        return web.json_response({"status": "error", "message": "Unauthorized."}, status=401)
        
    db_pool = request.app.get("db_pool")
    if not db_pool or isinstance(db_pool, Exception):
        return web.json_response({"status": "error", "message": "Database offline."}, status=503)
        
    spotify_token = await spotify_service.get_valid_token(db_pool, user_uuid)
    if not spotify_token:
        return web.json_response({"status": "error", "message": "Spotify not connected."}, status=401)
        
    playback = await spotify_service.fetch_currently_playing(spotify_token)
    if not playback or not playback.get("is_playing"):
        return web.json_response({"is_playing": False})
        
    item = playback.get("item", {})
    title = item.get("name", "Unknown Track")
    artists = ", ".join([a.get("name") for a in item.get("artists", [])])
    images = item.get("album", {}).get("images", [])
    cover_url = images[0].get("url") if images else ""
    
    progress_ms = playback.get("progress_ms", 0)
    duration_ms = item.get("duration_ms", 1)
    
    return web.json_response({
        "is_playing": True,
        "title": title,
        "artists": artists,
        "cover_url": cover_url,
        "progress_ms": progress_ms,
        "duration_ms": duration_ms
    })
