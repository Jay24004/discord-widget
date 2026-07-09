import asyncio
import time
from datetime import datetime, timezone, timedelta
import services.spotify as spotify_service
import services.discord as discord_service
from config import DISCORD_ID
from security.encryption import decrypt_token
import db.queries as queries

async def get_valid_token_by_account_id(db_pool, account_id) -> str | None:
    """Helper to get and auto-refresh a Spotify token by account_id without needing user_uuid."""
    if not db_pool:
        return None
    row = await db_pool.fetchrow(
        """
        SELECT access_token, refresh_token, expires_at
        FROM oauth_tokens
        WHERE account_id = $1;
        """,
        account_id
    )
    if not row:
        return None
        
    access_token = decrypt_token(row["access_token"])
    refresh_token = decrypt_token(row["refresh_token"]) if row["refresh_token"] else None
    expires_at = row["expires_at"]
    
    now = datetime.now(timezone.utc)
    if expires_at and now >= expires_at - timedelta(seconds=30):
        if refresh_token:
            print(f"[BG] Spotify token expired for account {account_id}. Refreshing...")
            try:
                res = await spotify_service.refresh_access_token(refresh_token)
                new_access = res.get("access_token")
                new_refresh = res.get("refresh_token") or refresh_token
                new_expires = datetime.now(timezone.utc) + timedelta(seconds=res.get("expires_in", 3600))
                
                await queries.update_oauth_tokens(db_pool, account_id, new_access, new_refresh, new_expires)
                return new_access
            except Exception as e:
                print(f"[BG] Error auto-refreshing Spotify token for {account_id}: {e}")
                return None
        return None
    return access_token

async def get_valid_discord_token_by_account_id(db_pool, account_id) -> str | None:
    """Helper to get and auto-refresh a Discord token by account_id without needing user_uuid."""
    if not db_pool:
        return None
    row = await db_pool.fetchrow(
        """
        SELECT access_token, refresh_token, expires_at
        FROM oauth_tokens
        WHERE account_id = $1;
        """,
        account_id
    )
    if not row:
        return None
        
    access_token = decrypt_token(row["access_token"])
    refresh_token = decrypt_token(row["refresh_token"]) if row["refresh_token"] else None
    expires_at = row["expires_at"]
    
    now = datetime.now(timezone.utc)
    if expires_at and now >= expires_at - timedelta(seconds=30):
        if refresh_token:
            print(f"[BG] Discord token expired for account {account_id}. Refreshing...")
            try:
                res = await discord_service.refresh_access_token(refresh_token)
                new_access = res.get("access_token")
                new_refresh = res.get("refresh_token") or refresh_token
                new_expires = datetime.now(timezone.utc) + timedelta(seconds=res.get("expires_in", 3600))
                
                await queries.update_oauth_tokens(db_pool, account_id, new_access, new_refresh, new_expires)
                return new_access
            except Exception as e:
                print(f"[BG] Error auto-refreshing Discord token for {account_id}: {e}")
                return None
        return None
    return access_token

async def update_account_statistics(db_pool, account_id):
    """Recomputes aggregate listening statistics from history and updates spotify_statistics without overwriting total_listening_seconds."""
    try:
        total_plays = await db_pool.fetchval(
            """
            SELECT COUNT(*) FROM spotify_history WHERE account_id = $1;
            """,
            account_id
        ) or 0
        
        initial_total_sec = await db_pool.fetchval(
            """
            SELECT COALESCE(SUM(duration_seconds), 0) FROM spotify_sessions WHERE account_id = $1 AND ended_at IS NOT NULL;
            """,
            account_id
        ) or 0
        
        fav_track = await db_pool.fetchrow(
            """
            SELECT track_id, COUNT(*) as cnt
            FROM spotify_history
            WHERE account_id = $1
            GROUP BY track_id ORDER BY cnt DESC LIMIT 1;
            """,
            account_id
        )
        fav_track_id = fav_track["track_id"] if fav_track else None
        fav_track_plays = fav_track["cnt"] if fav_track else 0
        
        fav_artist = await db_pool.fetchrow(
            """
            SELECT t.artist_id, COUNT(*) as cnt
            FROM spotify_history h
            JOIN spotify_tracks t ON h.track_id = t.spotify_id
            WHERE h.account_id = $1 AND t.artist_id IS NOT NULL AND t.artist_id != 'unknown'
            GROUP BY t.artist_id ORDER BY cnt DESC LIMIT 1;
            """,
            account_id
        )
        fav_artist_id = fav_artist["artist_id"] if fav_artist else None
        fav_artist_plays = fav_artist["cnt"] if fav_artist else 0
        
        unique_songs = await db_pool.fetchval(
            """
            SELECT COUNT(DISTINCT track_id) FROM spotify_history WHERE account_id = $1;
            """,
            account_id
        ) or 0
        
        longest_session = await db_pool.fetchval(
            """
            SELECT COALESCE(MAX(duration_seconds), 0) FROM spotify_sessions WHERE account_id = $1;
            """,
            account_id
        ) or 0
        
        await db_pool.execute(
            """
            INSERT INTO spotify_statistics (
                account_id, total_listening_seconds, total_plays,
                favorite_track_id, favorite_track_plays,
                favorite_artist_id, favorite_artist_plays,
                songs_explored, longest_session_seconds, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, NOW())
            ON CONFLICT (account_id)
            DO UPDATE SET
                total_plays = EXCLUDED.total_plays,
                favorite_track_id = EXCLUDED.favorite_track_id,
                favorite_track_plays = EXCLUDED.favorite_track_plays,
                favorite_artist_id = EXCLUDED.favorite_artist_id,
                favorite_artist_plays = EXCLUDED.favorite_artist_plays,
                songs_explored = EXCLUDED.songs_explored,
                longest_session_seconds = EXCLUDED.longest_session_seconds,
                updated_at = NOW();
            """,
            account_id, initial_total_sec, total_plays, fav_track_id, fav_track_plays, fav_artist_id, fav_artist_plays, unique_songs, longest_session
        )
    except Exception as e:
        print(f"[BG] Failed to update stats for {account_id}: {e}")

async def tracker_loop(app):
    """Background task that checks active listening and updates Discord widgets every 10 seconds."""
    from services.rate_limiter import rate_limiter
    print("[BG] Starting background listening & Discord widget tracker...")
    
    # In-memory account state dictionary: account_id -> state dict
    account_state = {}
    
    while True:
        try:
            await asyncio.sleep(5)  # Poll every 5 seconds
            start_t = time.time()
            db_pool = app.get("db_pool")
            if not db_pool or isinstance(db_pool, Exception):
                print("[BG] Database pool unavailable. Skipping cycle.")
                continue
                
            accounts = await db_pool.fetch(
                "SELECT id, user_id, provider_user_id, display_name FROM oauth_accounts WHERE provider = 'spotify';"
            )
            print(f"[BG] Starting 5s polling cycle for {len(accounts)} linked Spotify account(s)...")
            
            for acc in accounts:
                account_id = acc["id"]
                user_id = acc["user_id"]
                name = acc["display_name"] or acc["provider_user_id"]
                
                state = account_state.setdefault(account_id, {
                    "last_track_id": None,
                    "last_progress_ms": 0,
                    "last_is_playing": False,
                    "active_session_id": None,
                    "session_start_t": None,
                    "last_stats_update": 0.0,
                    "last_widget_sync": 0.0,
                })
                
                if rate_limiter.is_limited("spotify"):
                    print(f"[BG] Account '{name}' | Spotify rate-limited ({rate_limiter.get_wait_time('spotify'):.1f}s remaining). Skipping poll.")
                    continue
                
                token = await get_valid_token_by_account_id(db_pool, account_id)
                if not token:
                    print(f"[BG] Account '{name}' | Status: No valid Spotify token / disconnected")
                    continue
                    
                playback = await spotify_service.fetch_currently_playing(token)
                if rate_limiter.is_limited("spotify"):
                    print(f"[BG] Account '{name}' | Spotify rate limit triggered during fetch.")
                    continue
                
                is_playing = playback and playback.get("is_playing", False)
                item = playback.get("item", {}) if playback else {}
                track_id = item.get("id") if item else None
                now_t = time.time()
                track_changed = (state["last_track_id"] != track_id)
                
                if is_playing and item and track_id:
                    track_name = item.get("name", "Unknown Track")
                    duration_ms = item.get("duration_ms", 0)
                    progress_ms = playback.get("progress_ms", 0)
                    images = item.get("album", {}).get("images", [])
                    album_cover = images[0].get("url") if images else "https://i.scdn.co/image/ab676161000051747806507024f2b9ff9ef233ec"
                    
                    artists = item.get("artists", [])
                    artist_id = artists[0].get("id") if artists else "unknown"
                    artist_name = artists[0].get("name") if artists else "Unknown Artist"
                    
                    print(f"[BG] Account '{name}' | Playing: '{track_name}' by {artist_name} ({progress_ms // 1000}s / {duration_ms // 1000}s)")
                    
                    # 1. Start or resume listening session if none active
                    if not state["active_session_id"]:
                        existing_session = await db_pool.fetchrow(
                            """
                            SELECT id, started_at FROM spotify_sessions
                            WHERE account_id = $1 AND ended_at IS NULL
                            ORDER BY started_at DESC LIMIT 1;
                            """,
                            account_id
                        )
                        if existing_session:
                            state["active_session_id"] = existing_session["id"]
                            state["session_start_t"] = existing_session["started_at"].timestamp() if existing_session["started_at"] else now_t
                            print(f"[BG] Account '{name}' | Resumed existing listening session ({state['active_session_id']})")
                        else:
                            session_row = await db_pool.fetchrow(
                                """
                                INSERT INTO spotify_sessions (account_id, started_at, duration_seconds)
                                VALUES ($1, NOW(), 0) RETURNING id;
                                """,
                                account_id
                            )
                            state["active_session_id"] = session_row["id"]
                            state["session_start_t"] = now_t
                            print(f"[BG] Account '{name}' | Started new listening session ({state['active_session_id']})")
                    
                    # 2. Upsert Artist
                    if artist_id != "unknown":
                        await db_pool.execute(
                            """
                            INSERT INTO spotify_artists (spotify_id, name, updated_at)
                            VALUES ($1, $2, NOW())
                            ON CONFLICT (spotify_id) DO UPDATE SET name = EXCLUDED.name, updated_at = NOW();
                            """,
                            artist_id, artist_name
                        )
                    
                    # 3. Upsert Track
                    await db_pool.execute(
                        """
                        INSERT INTO spotify_tracks (spotify_id, name, artist_id, album_cover, duration_ms, updated_at)
                        VALUES ($1, $2, $3, $4, $5, NOW())
                        ON CONFLICT (spotify_id) DO UPDATE SET name = EXCLUDED.name, album_cover = EXCLUDED.album_cover, duration_ms = EXCLUDED.duration_ms, updated_at = NOW();
                        """,
                        track_id, track_name, artist_id, album_cover, duration_ms
                    )
                    
                    # 4. Progress-based time counting & completion detection (based on music seconds)
                    inc_sec = 0
                    if not track_changed and state["last_is_playing"]:
                        delta_ms = progress_ms - state["last_progress_ms"]
                        if 0 < delta_ms <= 30000:
                            inc_sec = int(round(delta_ms / 1000.0))
                        elif delta_ms > 30000:
                            inc_sec = 5
                    else:
                        inc_sec = min(5, max(1, progress_ms // 1000)) if progress_ms >= 1000 else 0
                    
                    is_completed = (duration_ms > 0 and progress_ms >= duration_ms * 0.90)
                    
                    last_play = await db_pool.fetchrow(
                        """
                        SELECT track_id, played_at FROM spotify_history
                        WHERE account_id = $1
                        ORDER BY played_at DESC LIMIT 1;
                        """,
                        account_id
                    )
                    
                    now_utc = datetime.now(timezone.utc)
                    record_new_play = False
                    if not last_play or last_play["track_id"] != track_id:
                        record_new_play = True
                    elif last_play["played_at"] < now_utc - timedelta(milliseconds=max(30000, duration_ms)):
                        record_new_play = True
                        
                    if record_new_play:
                        await db_pool.execute(
                            """
                            INSERT INTO spotify_history (account_id, session_id, track_id, played_at, listened_seconds, completed)
                            VALUES ($1, $2, $3, NOW(), $4, $5);
                            """,
                            account_id, state["active_session_id"], track_id, inc_sec, is_completed
                        )
                        print(f"[BG] Account '{name}' | Recorded new track play in history: '{track_name}' (+{inc_sec}s)")
                    elif inc_sec > 0 or is_completed:
                        await db_pool.execute(
                            """
                            UPDATE spotify_history
                            SET listened_seconds = listened_seconds + $1,
                                completed = CASE WHEN $2 = TRUE THEN TRUE ELSE completed END
                            WHERE id = (SELECT id FROM spotify_history WHERE account_id = $3 ORDER BY played_at DESC LIMIT 1);
                            """,
                            inc_sec, is_completed, account_id
                        )
                        if inc_sec > 0:
                            print(f"[BG] Account '{name}' | Accumulated +{inc_sec}s listening time to current track")
                    
                    # Keep track of current session in db (total of music seconds)
                    if inc_sec > 0 and state["active_session_id"]:
                        await db_pool.execute(
                            """
                            UPDATE spotify_sessions
                            SET duration_seconds = COALESCE(duration_seconds, 0) + $1
                            WHERE id = $2;
                            """,
                            inc_sec, state["active_session_id"]
                        )
                    
                    # 5. Throttled statistics update (every 60s)
                    if now_t - state["last_stats_update"] >= 60:
                        await update_account_statistics(db_pool, account_id)
                        state["last_stats_update"] = now_t
                        print(f"[BG] Account '{name}' | Recomputed aggregate listening statistics.")
                else:
                    print(f"[BG] Account '{name}' | Status: Idle / Not Playing Music")
                    track_name = "Not Playing"
                    artist_name = "None"
                    album_cover = "https://i.scdn.co/image/ab676161000051747806507024f2b9ff9ef233ec"
                    
                    # Once the session ends, add to total time and clear current session
                    open_sessions = await db_pool.fetch(
                        """
                        SELECT id, COALESCE(duration_seconds, 0) AS duration_seconds
                        FROM spotify_sessions
                        WHERE account_id = $1 AND (id = $2 OR ended_at IS NULL);
                        """,
                        account_id, state["active_session_id"]
                    )
                    if open_sessions:
                        total_session_seconds = sum(row["duration_seconds"] for row in open_sessions)
                        session_ids = [row["id"] for row in open_sessions]
                        
                        await db_pool.execute(
                            """
                            UPDATE spotify_sessions
                            SET ended_at = NOW()
                            WHERE account_id = $1 AND id = ANY($2::uuid[]);
                            """,
                            account_id, session_ids
                        )
                        
                        if total_session_seconds > 0:
                            await db_pool.execute(
                                """
                                INSERT INTO spotify_statistics (
                                    account_id, total_listening_seconds, updated_at
                                )
                                VALUES ($1, $2, NOW())
                                ON CONFLICT (account_id)
                                DO UPDATE SET
                                    total_listening_seconds = COALESCE(spotify_statistics.total_listening_seconds, 0) + EXCLUDED.total_listening_seconds,
                                    updated_at = NOW();
                                """,
                                account_id, total_session_seconds
                            )
                        
                        print(f"[BG] Account '{name}' | Closed session(s) ({session_ids}, total music seconds: {total_session_seconds}s). Added to total listening time.")
                        
                        state["active_session_id"] = None
                        state["session_start_t"] = None
                        
                        await update_account_statistics(db_pool, account_id)
                        state["last_stats_update"] = now_t
                
                # 6. Throttled & responsive Discord Profile Widget sync (every 30s or on track/state change)
                should_sync_widget = (
                    (now_t - state["last_widget_sync"] >= 30) or
                    track_changed or
                    (state["last_is_playing"] != is_playing)
                )
                
                if should_sync_widget:
                    discord_acc = await db_pool.fetchrow(
                        "SELECT id, provider_user_id FROM oauth_accounts WHERE user_id = $1 AND provider = 'discord';",
                        user_id
                    )
                    if discord_acc:
                        discord_token = await get_valid_discord_token_by_account_id(db_pool, discord_acc["id"])
                        if discord_token:
                            stats = await queries.get_spotify_stats(db_pool, account_id) or {}
                            total_sec = stats.get("total_listening_seconds") or 0
                            listening_time_str = f"{total_sec // 3600}h {(total_sec % 3600) // 60}m" if total_sec >= 3600 else f"{total_sec // 60}m {total_sec % 60}s"
                            
                            longest_sec = stats.get("longest_session_seconds") or 0
                            longest_str = f"{longest_sec // 3600}h {(longest_sec % 3600) // 60}m" if longest_sec >= 3600 else f"{longest_sec // 60}m"
                            
                            fav_song = stats.get("track_name") or "None"
                            fav_artist = stats.get("artist_name") or "None"
                            songs_explored_val = str(stats.get("songs_explored") or 0)
                            fav_genre = stats.get("favorite_genre") or "Various"
                            fav_song_cover = stats.get("track_cover") or "https://i.scdn.co/image/ab676161000051747806507024f2b9ff9ef233ec"
                            fav_artist_image = stats.get("artist_image") or fav_song_cover
                            
                            widget_payload = {
                                "data": {
                                    "dynamic": [
                                        {"type": 1, "name": "SongTitle", "value": str(track_name)},
                                        {"type": 3, "name": "SongImage", "value": {"url": str(album_cover)}},
                                        {"type": 1, "name": "Artist", "value": str(artist_name)},
                                        {"type": 3, "name": "Favorite_Artist", "value": {"url": str(fav_artist_image)}},
                                        {"type": 1, "name": "Favorite_Artist_Name", "value": str(fav_artist)},
                                        {"type": 1, "name": "Favorite_Song_Name", "value": str(fav_song)},
                                        {"type": 3, "name": "Favorite_Song_Image", "value": {"url": str(fav_song_cover)}},
                                        {"type": 1, "name": "Listening_Time_Value", "value": str(listening_time_str)},
                                        {"type": 1, "name": "Longgest_Session_Time", "value": str(longest_str)}
                                    ]
                                }
                            }
                            
                            success = await discord_service.update_discord_widget(discord_token, DISCORD_ID, discord_acc["provider_user_id"], widget_payload)
                            if success:
                                state["last_widget_sync"] = now_t
                                print(f"[BG] Account '{name}' | Successfully synced Discord Profile Widget (Song: {track_name}, Fav: {fav_song})")
                
                # Update state for next cycle
                state["last_track_id"] = track_id
                if not is_playing or track_changed or inc_sec > 0 or (is_playing and progress_ms < state["last_progress_ms"]):
                    state["last_progress_ms"] = progress_ms if is_playing else 0
                state["last_is_playing"] = is_playing
                
            elapsed = int((time.time() - start_t) * 1000)
            print(f"[BG] Polling cycle completed in {elapsed}ms.\n")
                
        except asyncio.CancelledError:
            print("[BG] Background listening tracker stopped.")
            break
        except Exception as e:
            print(f"[BG] Error in background listening tracker loop: {e}")

async def start_background_tracker(app):
    """Startup hook to launch the background listening tracker."""
    app["bg_tracker_task"] = asyncio.create_task(tracker_loop(app))

async def stop_background_tracker(app):
    """Cleanup hook to cancel the background listening tracker."""
    task = app.get("bg_tracker_task")
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
