from aiohttp import web
from security.session import get_session_user
import services.discord as discord_service
import services.spotify as spotify_service

async def refresh(request):
    """API endpoint to refresh OAuth tokens for a given provider without exposing tokens to the client."""
    user_uuid = get_session_user(request)
    if not user_uuid:
        return web.json_response({"error": "Unauthorized. Active session required."}, status=401)
        
    provider = request.match_info.get("provider", "").lower()
    db_pool = request.app.get("db_pool")
    if not db_pool or isinstance(db_pool, Exception):
        return web.json_response({"error": "Database offline or unavailable."}, status=503)
        
    if provider == "discord":
        token = await discord_service.get_valid_token(db_pool, user_uuid)
    elif provider == "spotify":
        token = await spotify_service.get_valid_token(db_pool, user_uuid)
    else:
        return web.json_response({"error": f"Unsupported provider: {provider}"}, status=400)
        
    if token:
        # Do not return the actual token string to prevent sensitive info exposure
        return web.json_response({"status": "success", "message": f"{provider.capitalize()} token refreshed successfully.", "provider": provider})
    else:
        return web.json_response({"error": f"Failed to refresh {provider} token."}, status=500)
