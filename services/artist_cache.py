"""Background artist photo/genre cache.

Looks up ONE uncached artist per interval, and only for accounts that have no open
listening session, so it never competes with live playback polling. If Spotify ever
answers 429 the cache pauses for ARTIST_CACHE_COOLDOWN_SECONDS (24h by default),
whatever Retry-After says. The pause is stored in the DB so a restart keeps it.
"""
import asyncio
import time

import db.queries as queries
import services.spotify as spotify_service
from config import ARTIST_CACHE_INTERVAL_SECONDS, ARTIST_CACHE_COOLDOWN_SECONDS
from services.rate_limiter import rate_limiter

PAUSE_KEY = "artist_cache_paused_until"


def _log(msg: str):
    print(f"[CACHE] {msg}")


async def _paused_until(db_pool) -> float:
    try:
        value = await queries.get_app_state(db_pool, PAUSE_KEY)
        return float(value) if value else 0.0
    except Exception as e:
        _log(f"Could not read pause state (has init_db.py been run?): {e}")
        return 0.0


async def _pause(db_pool, reason: str):
    until = time.time() + ARTIST_CACHE_COOLDOWN_SECONDS
    try:
        await queries.set_app_state(db_pool, PAUSE_KEY, str(until))
    except Exception as e:
        _log(f"Could not persist pause state: {e}")
    _log(f"{reason}. Pausing artist cache for {ARTIST_CACHE_COOLDOWN_SECONDS / 3600:.0f}h "
         f"(until {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(until))}).")
    return until


async def cache_one_artist(db_pool, paused_until: float) -> float:
    """Runs one cache step. Returns the (possibly updated) paused-until timestamp."""
    from services.background import get_valid_token_by_account_id  # avoid import cycle

    if time.time() < paused_until:
        return paused_until
    if any(rate_limiter.is_limited(s) for s in (spotify_service.PLAYER, spotify_service.CATALOG)):
        # Someone else (the playback tracker) just got a 429 from Spotify
        return await _pause(db_pool, "Spotify rate limit is active")

    idle_accounts = await db_pool.fetch(
        """
        SELECT a.id FROM oauth_accounts a
        WHERE a.provider = 'spotify'
          AND NOT EXISTS (SELECT 1 FROM spotify_sessions s
                          WHERE s.account_id = a.id AND s.ended_at IS NULL);
        """
    )
    for acc in idle_accounts:
        pending = await queries.get_artists_needing_enrichment(db_pool, acc["id"], limit=1)
        if not pending:
            continue
        token = await get_valid_token_by_account_id(db_pool, acc["id"])
        if not token:
            continue

        artist_id = pending[0]
        status, details = await spotify_service.fetch_artist(token, artist_id)
        if status == "rate_limited":
            return await _pause(db_pool, f"HTTP 429 while caching artist {artist_id}")
        if status == "ok":
            await queries.save_artist_details(db_pool, {artist_id: details})
            left = len(await queries.get_artists_needing_enrichment(db_pool, acc["id"], limit=1000))
            _log(f"Cached artist {artist_id} (photo: {'yes' if details['image_url'] else 'none'}, "
                 f"genres: {len(details['genres'])}). {left} left.")
        elif status == "not_found":
            # Mark as looked-up so it is not retried every minute
            await queries.save_artist_details(db_pool, {artist_id: {"image_url": None, "genres": []}})
            _log(f"Artist {artist_id} not found on Spotify; marked as done.")
        return paused_until  # one artist per interval, across all accounts
    return paused_until


async def artist_cache_loop(app):
    _log(f"Starting artist photo cache (1 artist / {ARTIST_CACHE_INTERVAL_SECONDS}s while idle, "
         f"{ARTIST_CACHE_COOLDOWN_SECONDS / 3600:.0f}h pause on 429).")
    paused_until = None
    while True:
        try:
            await asyncio.sleep(ARTIST_CACHE_INTERVAL_SECONDS)
            db_pool = app.get("db_pool")
            if not db_pool or isinstance(db_pool, Exception):
                continue
            if paused_until is None:
                paused_until = await _paused_until(db_pool)
                if paused_until > time.time():
                    _log(f"Resuming saved pause: {(paused_until - time.time()) / 3600:.1f}h left.")
            paused_until = await cache_one_artist(db_pool, paused_until)
        except asyncio.CancelledError:
            _log("Artist photo cache stopped.")
            break
        except Exception as e:
            _log(f"Error in artist cache loop: {e}")


async def start_artist_cache(app):
    app["artist_cache_task"] = asyncio.create_task(artist_cache_loop(app))


async def stop_artist_cache(app):
    task = app.get("artist_cache_task")
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
