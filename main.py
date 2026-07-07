from aiohttp import web
from config import PORT, DB_HOST, DB_PORT, DISCORD_ID, SPOTIFY_CLIENT_ID
from db.pool import init_db, close_db
from routes.auth import login_discord, login_spotify, callback, logout
from routes.dashboard import index
from routes.tokens import refresh
from routes.player import toggle, current

def main():
    print(f"Starting Unified Auth Server on http://localhost:{PORT}")
    print(f"PostgreSQL target host: {DB_HOST}:{DB_PORT}")
    print(f"Discord Application ID: {DISCORD_ID}")
    print(f"Spotify Client ID: {SPOTIFY_CLIENT_ID}")
    
    app = web.Application()
    app.on_startup.append(init_db)
    app.on_cleanup.append(close_db)

    app.router.add_get('/', index)
    app.router.add_get('/login/discord', login_discord)
    app.router.add_get('/login/spotify', login_spotify)
    app.router.add_get('/callback', callback)
    app.router.add_get('/refresh/{provider}', refresh)
    app.router.add_get('/logout', logout)
    app.router.add_post('/player/toggle', toggle)
    app.router.add_get('/player/current', current)

    web.run_app(app, host='0.0.0.0', port=PORT)

if __name__ == '__main__':
    main()