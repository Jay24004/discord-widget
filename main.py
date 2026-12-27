import time
from aiohttp import web
from config import PORT, HOST, DB_HOST, DB_PORT, DISCORD_ID, SPOTIFY_CLIENT_ID
from db.pool import init_db, close_db
from routes.auth import login_discord, login_spotify, callback, logout
from routes.dashboard import index
from routes.tokens import refresh
from routes.player import toggle, current
from routes.room import (
    join_page_handler,
    create_room_handler,
    join_room_handler,
    view_room_handler,
    room_state_handler,
    room_search_handler,
    room_add_track_handler,
    room_add_many_handler,
    room_move_track_handler,
    room_remove_track_handler,
    room_play_item_handler,
    room_owner_skip_handler,
    room_vote_skip_handler,
    room_vote_remove_handler,
    room_close_handler,
)
from services.background import start_background_tracker, stop_background_tracker
from services.artist_cache import start_artist_cache, stop_artist_cache

@web.middleware
async def request_logger_middleware(request, handler):
    """Middleware to log detailed HTTP request info (IP, path, status, timing, User-Agent) to the terminal."""
    start_time = time.time()
    client_ip = request.headers.get("X-Forwarded-For", request.headers.get("X-Real-IP", request.remote or "unknown")).split(",")[0].strip()
    ua = request.headers.get("User-Agent", "unknown")
    if len(ua) > 45:
        ua = ua[:42] + "..."
        
    try:
        response = await handler(request)
        elapsed = int((time.time() - start_time) * 1000)
        print(f"[LOG] {client_ip} | {request.method} {request.path_qs} -> Status: {response.status} ({elapsed}ms) | UA: {ua}")
        return response
    except web.HTTPException as ex:
        elapsed = int((time.time() - start_time) * 1000)
        print(f"[LOG] {client_ip} | {request.method} {request.path_qs} -> Status: {ex.status} ({elapsed}ms) | UA: {ua}")
        raise
    except Exception as ex:
        elapsed = int((time.time() - start_time) * 1000)
        print(f"[LOG] {client_ip} | {request.method} {request.path_qs} -> Status: 500 ERROR ({elapsed}ms) | Exception: {ex} | UA: {ua}")
        raise

def main():
    print(f"Starting Unified Auth Server on http://{HOST}:{PORT}")
    print(f"PostgreSQL target host: {DB_HOST}:{DB_PORT}")
    print(f"Discord Application ID: {DISCORD_ID}")
    print(f"Spotify Client ID: {SPOTIFY_CLIENT_ID}")
    
    app = web.Application(middlewares=[request_logger_middleware])
    app.on_startup.append(init_db)
    app.on_startup.append(start_background_tracker)
    app.on_startup.append(start_artist_cache)
    app.on_cleanup.append(close_db)
    app.on_cleanup.append(stop_background_tracker)
    app.on_cleanup.append(stop_artist_cache)

    app.router.add_get('/', index)
    app.router.add_get('/login/discord', login_discord)
    app.router.add_get('/login/spotify', login_spotify)
    app.router.add_get('/callback', callback)
    app.router.add_get('/refresh/{provider}', refresh)
    app.router.add_get('/logout', logout)
    app.router.add_post('/player/toggle', toggle)
    app.router.add_get('/player/current', current)

    app.router.add_get('/join', join_page_handler)
    app.router.add_post('/room/create', create_room_handler)
    app.router.add_post('/room/join', join_room_handler)
    app.router.add_get('/room/{code}', view_room_handler)
    app.router.add_get('/room/{code}/state', room_state_handler)
    app.router.add_get('/room/{code}/search', room_search_handler)
    app.router.add_post('/room/{code}/queue', room_add_track_handler)
    app.router.add_post('/room/{code}/queue/bulk', room_add_many_handler)
    app.router.add_post('/room/{code}/queue/{item_id}/move', room_move_track_handler)
    app.router.add_post('/room/{code}/queue/{item_id}/remove', room_remove_track_handler)
    app.router.add_post('/room/{code}/queue/{item_id}/play', room_play_item_handler)
    app.router.add_post('/room/{code}/queue/{item_id}/vote-remove', room_vote_remove_handler)
    app.router.add_post('/room/{code}/skip', room_owner_skip_handler)
    app.router.add_post('/room/{code}/vote-skip', room_vote_skip_handler)
    app.router.add_post('/room/{code}/close', room_close_handler)

    web.run_app(app, host=HOST, port=PORT)

if __name__ == '__main__':
    main()