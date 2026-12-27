import asyncio
import time
from datetime import datetime, timezone, timedelta
import services.room_player as room_player
import services.spotify as spotify_service
import services.discord as discord_service
from config import DISCORD_ID, STATS_TIMEZONE, SESSION_GRACE_SECONDS
from security.encryption import decrypt_token
import db.queries as queries
import db.room_queries as room_queries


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
        account_id,
    )
    if not row:
        return None

    access_token = decrypt_token(row["access_token"])
    refresh_token = (
        decrypt_token(row["refresh_token"]) if row["refresh_token"] else None
    )
    expires_at = row["expires_at"]

    now = datetime.now(timezone.utc)
    if expires_at and now >= expires_at - timedelta(seconds=30):
        if refresh_token:
            print(f"[BG] Spotify token expired for account {account_id}. Refreshing...")
            try:
                res = await spotify_service.refresh_access_token(refresh_token)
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
        account_id,
    )
    if not row:
        return None

    access_token = decrypt_token(row["access_token"])
    refresh_token = (
        decrypt_token(row["refresh_token"]) if row["refresh_token"] else None
    )
    expires_at = row["expires_at"]

    now = datetime.now(timezone.utc)
    if expires_at and now >= expires_at - timedelta(seconds=30):
        if refresh_token:
            print(f"[BG] Discord token expired for account {account_id}. Refreshing...")
            try:
                res = await discord_service.refresh_access_token(refresh_token)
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
                print(f"[BG] Error auto-refreshing Discord token for {account_id}: {e}")
                return None
        return None
    return access_token


DEFAULT_COVER = "https://cdn.discordapp.com/embed/avatars/0.png"

WIDGET_REFRESH_SECONDS = 60  # how often changing stats are pushed while nothing else happens
WIDGET_MIN_GAP_SECONDS = 15  # between two updates, even when skipping through songs
WIDGET_FAILURE_PAUSE_SECONDS = 15 * 60  # after Discord rejects an update
IDLE_STATS_REFRESH_SECONDS = 10 * 60  # keep streaks correct across midnight while idle


async def close_open_sessions(db_pool, account_id, name, session_ids, ended_at):
    """Closes the given (or all open) sessions at ended_at and adds them to total listening time."""
    if session_ids is None:
        session_ids = [
            r["id"]
            for r in await db_pool.fetch(
                "SELECT id FROM spotify_sessions WHERE account_id = $1 AND ended_at IS NULL;",
                account_id,
            )
        ]
    if not session_ids:
        return
    total = await queries.close_sessions(db_pool, account_id, session_ids, ended_at)
    print(
        f"[BG] Account '{name}' | Closed session(s) {session_ids} at {ended_at:%H:%M:%S} UTC "
        f"(music seconds: {total}s). Added to total listening time."
    )


def _text(value, limit: int = 100) -> str:
    value = str(value or "").strip() or "—"
    return value if len(value) <= limit else value[: limit - 1] + "…"


def _image(url) -> dict:
    return {"url": str(url or DEFAULT_COVER)}


def _days(n) -> str:
    n = int(n or 0)
    return f"{n} day" if n == 1 else f"{n} days"


async def build_widget_payload(db_pool, account_id, now_playing: dict | None) -> dict:
    """Builds the Discord profile widget payload. now_playing = {title, artist, cover} or None."""
    stats = await queries.get_spotify_stats(db_pool, account_id) or {}
    top = await queries.get_top_tracks(db_pool, account_id, limit=3)
    session_sec = await queries.get_current_session_seconds(db_pool, account_id)

    if now_playing:
        song_title, song_artist, song_cover = (
            now_playing["title"],
            now_playing["artist"],
            now_playing["cover"],
        )
    else:
        last = await queries.get_last_played(db_pool, account_id)
        song_title = "Not playing right now"
        song_artist = (
            f"Last: {last['name']} · {last['artist'] or 'Unknown'}" if last else None
        )
        song_cover = (last or {}).get("cover")

    fav_song_cover = stats.get("track_cover")
    # Never borrow the favorite *song* cover for the artist: use the artist photo,
    # else the cover of that artist's own most-played track.
    fav_artist_image = stats.get("artist_image") or stats.get("artist_fallback_cover")
    genre = stats.get("favorite_genre")

    dynamic = [
        {"type": 1, "name": "SongTitle", "value": _text(song_title)},
        {"type": 3, "name": "SongImage", "value": _image(song_cover)},
        {"type": 1, "name": "Artist", "value": _text(song_artist)},
        {"type": 3, "name": "Favorite_Artist", "value": _image(fav_artist_image)},
        {
            "type": 1,
            "name": "Favorite_Artist_Name",
            "value": _text(stats.get("artist_name")),
        },
        {
            "type": 1,
            "name": "Favorite_Song_Name",
            "value": _text(stats.get("track_name")),
        },
        {"type": 3, "name": "Favorite_Song_Image", "value": _image(fav_song_cover)},
        {
            "type": 1,
            "name": "Listening_Time_Value",
            "value": queries.format_duration(stats.get("total_listening_seconds")),
        },
        # Name kept as-is (typo included) because the widget template in the Discord portal references it
        {
            "type": 1,
            "name": "Longgest_Session_Time",
            "value": queries.format_duration(stats.get("longest_session_seconds")),
        },
        # --- new stats
        {
            "type": 1,
            "name": "Current_Session_Time",
            "value": queries.format_duration(session_sec)
            if session_sec
            else "Not listening",
        },
        {
            "type": 1,
            "name": "Current_Streak",
            "value": _days(stats.get("current_streak")),
        },
        {
            "type": 1,
            "name": "Longest_Streak",
            "value": _days(stats.get("longest_streak")),
        },
        {
            "type": 1,
            "name": "Top_Genre",
            "value": _text(genre.title() if genre else None),
        },
        {
            "type": 1,
            "name": "Songs_Explored",
            "value": str(stats.get("songs_explored") or 0),
        },
        {"type": 1, "name": "Total_Plays", "value": str(stats.get("total_plays") or 0)},
        {
            "type": 1,
            "name": "Top_Tracks",
            "value": _text(
                " · ".join(f"{i}. {t['name']}" for i, t in enumerate(top, 1)), 150
            ),
        },
    ]
    for i in range(1, 4):
        t = top[i - 1] if i <= len(top) else {}
        dynamic += [
            {"type": 1, "name": f"Top_Track_{i}_Name", "value": _text(t.get("name"))},
            {
                "type": 1,
                "name": f"Top_Track_{i}_Artist",
                "value": _text(t.get("artist")),
            },
            {
                "type": 3,
                "name": f"Top_Track_{i}_Image",
                "value": _image(t.get("cover")),
            },
        ]
    return {"data": {"dynamic": dynamic}}


def widget_sync_due(state: dict, changed: bool, now: float) -> bool:
    """Decides if the widget should sync now. Changes are remembered until they can be sent."""
    state["widget_pending"] = state["widget_pending"] or changed
    if now < state["widget_not_before"]:
        return False
    return state["widget_pending"] or now - state["last_widget_sync"] >= WIDGET_REFRESH_SECONDS


async def sync_widget(state: dict, now: float, token: str, discord_user_id: str, payload: dict) -> bool:
    """Sends the payload if it changed. Returns True when Discord accepted an update."""
    from services.rate_limiter import rate_limiter

    if payload != state["widget_payload"]:
        if not await discord_service.update_discord_widget(token, DISCORD_ID, discord_user_id, payload):
            # One account Discord keeps rejecting must not use up the limit shared by all accounts
            wait = rate_limiter.get_wait_time("discord_widget") or WIDGET_FAILURE_PAUSE_SECONDS
            state["widget_not_before"] = now + wait
            return False
        state["widget_payload"] = payload
        state["widget_not_before"] = now + WIDGET_MIN_GAP_SECONDS
        sent = True
    else:
        sent = False
    state["last_widget_sync"] = now
    state["widget_pending"] = False
    return sent


async def update_account_statistics(db_pool, account_id):
    """Recomputes aggregate listening statistics from history and updates spotify_statistics without overwriting total_listening_seconds."""
    try:
        total_plays = (
            await db_pool.fetchval(
                """
            SELECT COUNT(*) FROM spotify_history WHERE account_id = $1;
            """,
                account_id,
            )
            or 0
        )

        initial_total_sec = (
            await db_pool.fetchval(
                """
            SELECT COALESCE(SUM(duration_seconds), 0) FROM spotify_sessions WHERE account_id = $1 AND ended_at IS NOT NULL;
            """,
                account_id,
            )
            or 0
        )

        fav_track = await db_pool.fetchrow(
            """
            SELECT track_id, COUNT(*) as cnt
            FROM spotify_history
            WHERE account_id = $1
            GROUP BY track_id ORDER BY cnt DESC LIMIT 1;
            """,
            account_id,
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
            account_id,
        )
        fav_artist_id = fav_artist["artist_id"] if fav_artist else None
        fav_artist_plays = fav_artist["cnt"] if fav_artist else 0

        unique_songs = (
            await db_pool.fetchval(
                """
            SELECT COUNT(DISTINCT track_id) FROM spotify_history WHERE account_id = $1;
            """,
                account_id,
            )
            or 0
        )

        longest_session = (
            await db_pool.fetchval(
                """
            SELECT COALESCE(MAX(duration_seconds), 0) FROM spotify_sessions WHERE account_id = $1;
            """,
                account_id,
            )
            or 0
        )

        current_streak, longest_streak = await queries.compute_streaks(
            db_pool, account_id, STATS_TIMEZONE
        )

        try:
            fav_genre = await queries.compute_favorite_genre(db_pool, account_id)
        except Exception as e:
            print(f"[BG] Genre computation failed (has init_db.py been run?): {e}")
            fav_genre = None

        await db_pool.execute(
            """
            INSERT INTO spotify_statistics (
                account_id, total_listening_seconds, total_plays,
                favorite_track_id, favorite_track_plays,
                favorite_artist_id, favorite_artist_plays,
                songs_explored, longest_session_seconds,
                current_streak, longest_streak, favorite_genre, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, NOW())
            ON CONFLICT (account_id)
            DO UPDATE SET
                total_plays = EXCLUDED.total_plays,
                favorite_track_id = EXCLUDED.favorite_track_id,
                favorite_track_plays = EXCLUDED.favorite_track_plays,
                favorite_artist_id = EXCLUDED.favorite_artist_id,
                favorite_artist_plays = EXCLUDED.favorite_artist_plays,
                songs_explored = EXCLUDED.songs_explored,
                longest_session_seconds = EXCLUDED.longest_session_seconds,
                current_streak = EXCLUDED.current_streak,
                longest_streak = EXCLUDED.longest_streak,
                favorite_genre = COALESCE(EXCLUDED.favorite_genre, spotify_statistics.favorite_genre),
                updated_at = NOW();
            """,
            account_id,
            initial_total_sec,
            total_plays,
            fav_track_id,
            fav_track_plays,
            fav_artist_id,
            fav_artist_plays,
            unique_songs,
            longest_session,
            current_streak,
            longest_streak,
            fav_genre,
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
            print(
                f"[BG] Starting 5s polling cycle for {len(accounts)} linked Spotify account(s)..."
            )

            for acc in accounts:
                account_id = acc["id"]
                user_id = acc["user_id"]
                name = acc["display_name"] or acc["provider_user_id"]

                state = account_state.setdefault(
                    account_id,
                    {
                        "last_track_id": None,
                        "last_progress_ms": 0,
                        "last_duration_ms": 0,
                        "last_track_ids": [],
                        "room_advanced": False,  # next song already started for this ending
                        "last_is_playing": False,
                        "active_session_id": None,
                        "session_start_t": None,
                        "last_stats_update": 0.0,
                        "last_widget_sync": 0.0,
                        "widget_pending": False,  # a change is waiting to be sent
                        "widget_not_before": 0.0,
                        "widget_payload": None,  # last payload Discord accepted
                        "idle_since_t": None,  # when music stopped (pause grace timer)
                        "last_active_t": None,  # last poll that saw music playing
                    },
                )

                if rate_limiter.is_limited(spotify_service.PLAYER):
                    print(
                        f"[BG] Account '{name}' | Spotify rate-limited ({rate_limiter.get_wait_time(spotify_service.PLAYER):.1f}s remaining). Skipping poll."
                    )
                    continue

                token = await get_valid_token_by_account_id(db_pool, account_id)
                if not token:
                    print(
                        f"[BG] Account '{name}' | Status: No valid Spotify token / disconnected"
                    )
                    continue

                if not spotify_service.should_poll(token):
                    continue

                playback = await spotify_service.fetch_currently_playing(token)
                if rate_limiter.is_limited(spotify_service.PLAYER):
                    print(
                        f"[BG] Account '{name}' | Spotify rate limit triggered during fetch."
                    )
                    continue

                is_playing = playback and playback.get("is_playing", False)
                item = playback.get("item", {}) if playback else {}
                track_id = item.get("id") if item else None
                now_t = time.time()
                track_changed = state["last_track_id"] != track_id

                if is_playing and item and track_id:
                    track_name = item.get("name", "Unknown Track")
                    duration_ms = item.get("duration_ms", 0)
                    progress_ms = playback.get("progress_ms", 0)
                    images = item.get("album", {}).get("images", [])
                    album_cover = (
                        images[0].get("url")
                        if images
                        else None
                    )

                    artists = item.get("artists", [])
                    artist_id = artists[0].get("id") if artists else "unknown"
                    artist_name = (
                        artists[0].get("name") if artists else "Unknown Artist"
                    )

                    print(
                        f"[BG] Account '{name}' | Playing: '{track_name}' by {artist_name} ({progress_ms // 1000}s / {duration_ms // 1000}s)"
                    )

                    state["idle_since_t"] = None
                    state["last_active_t"] = now_t

                    # 1. Start or resume listening session if none active
                    if not state["active_session_id"]:
                        existing_session = await db_pool.fetchrow(
                            """
                            SELECT id, started_at FROM spotify_sessions
                            WHERE account_id = $1 AND ended_at IS NULL
                            ORDER BY started_at DESC LIMIT 1;
                            """,
                            account_id,
                        )
                        if existing_session:
                            # Leftover open session (e.g. after a restart): only resume it if music
                            # stopped less than the grace period ago, otherwise close it where it really ended.
                            last_activity = await queries.get_session_last_activity(
                                db_pool, existing_session["id"]
                            )
                            if (
                                last_activity
                                and now_t - last_activity.timestamp()
                                > SESSION_GRACE_SECONDS
                            ):
                                await close_open_sessions(
                                    db_pool, account_id, name, None, last_activity
                                )
                                existing_session = None
                        if existing_session:
                            state["active_session_id"] = existing_session["id"]
                            state["session_start_t"] = (
                                existing_session["started_at"].timestamp()
                                if existing_session["started_at"]
                                else now_t
                            )
                            print(
                                f"[BG] Account '{name}' | Resumed existing listening session ({state['active_session_id']})"
                            )
                        else:
                            session_row = await db_pool.fetchrow(
                                """
                                INSERT INTO spotify_sessions (account_id, started_at, duration_seconds)
                                VALUES ($1, NOW(), 0) RETURNING id;
                                """,
                                account_id,
                            )
                            state["active_session_id"] = session_row["id"]
                            state["session_start_t"] = now_t
                            print(
                                f"[BG] Account '{name}' | Started new listening session ({state['active_session_id']})"
                            )

                    # 2. Upsert Artist
                    if artist_id != "unknown":
                        await db_pool.execute(
                            """
                            INSERT INTO spotify_artists (spotify_id, name, updated_at)
                            VALUES ($1, $2, NOW())
                            ON CONFLICT (spotify_id) DO UPDATE SET name = EXCLUDED.name, updated_at = NOW();
                            """,
                            artist_id,
                            artist_name,
                        )

                    # 3. Upsert Track
                    await db_pool.execute(
                        """
                        INSERT INTO spotify_tracks (spotify_id, name, artist_id, album_cover, duration_ms, updated_at)
                        VALUES ($1, $2, $3, $4, $5, NOW())
                        ON CONFLICT (spotify_id) DO UPDATE SET name = EXCLUDED.name, album_cover = EXCLUDED.album_cover, duration_ms = EXCLUDED.duration_ms, updated_at = NOW();
                        """,
                        track_id,
                        track_name,
                        artist_id,
                        album_cover,
                        duration_ms,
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
                        inc_sec = (
                            min(5, max(1, progress_ms // 1000))
                            if progress_ms >= 1000
                            else 0
                        )

                    is_completed = duration_ms > 0 and progress_ms >= duration_ms * 0.90

                    last_play = await db_pool.fetchrow(
                        """
                        SELECT track_id, played_at FROM spotify_history
                        WHERE account_id = $1
                        ORDER BY played_at DESC LIMIT 1;
                        """,
                        account_id,
                    )

                    now_utc = datetime.now(timezone.utc)
                    record_new_play = False
                    if not last_play or last_play["track_id"] != track_id:
                        record_new_play = True
                    elif last_play["played_at"] < now_utc - timedelta(
                        milliseconds=max(30000, duration_ms)
                    ):
                        record_new_play = True

                    if record_new_play:
                        await db_pool.execute(
                            """
                            INSERT INTO spotify_history (account_id, session_id, track_id, played_at, listened_seconds, completed)
                            VALUES ($1, $2, $3, NOW(), $4, $5);
                            """,
                            account_id,
                            state["active_session_id"],
                            track_id,
                            inc_sec,
                            is_completed,
                        )
                        print(
                            f"[BG] Account '{name}' | Recorded new track play in history: '{track_name}' (+{inc_sec}s)"
                        )
                    elif inc_sec > 0 or is_completed:
                        await db_pool.execute(
                            """
                            UPDATE spotify_history
                            SET listened_seconds = listened_seconds + $1,
                                completed = CASE WHEN $2 = TRUE THEN TRUE ELSE completed END
                            WHERE id = (SELECT id FROM spotify_history WHERE account_id = $3 ORDER BY played_at DESC LIMIT 1);
                            """,
                            inc_sec,
                            is_completed,
                            account_id,
                        )
                        if inc_sec > 0:
                            print(
                                f"[BG] Account '{name}' | Accumulated +{inc_sec}s listening time to current track"
                            )

                    # Keep track of current session in db (total of music seconds)
                    if inc_sec > 0 and state["active_session_id"]:
                        await db_pool.execute(
                            """
                            UPDATE spotify_sessions
                            SET duration_seconds = COALESCE(duration_seconds, 0) + $1
                            WHERE id = $2;
                            """,
                            inc_sec,
                            state["active_session_id"],
                        )

                    # 5. Throttled statistics update (every 60s)
                    if now_t - state["last_stats_update"] >= 60:
                        await update_account_statistics(db_pool, account_id)
                        state["last_stats_update"] = now_t
                        print(
                            f"[BG] Account '{name}' | Recomputed aggregate listening statistics."
                        )
                else:
                    print(f"[BG] Account '{name}' | Status: Idle / Not Playing Music")
                    track_name = "Not Playing"

                    # Short pauses keep the session open; it only ends after SESSION_GRACE_SECONDS
                    # without music, and is closed at the moment the music actually stopped.
                    open_ids = [
                        r["id"]
                        for r in await db_pool.fetch(
                            "SELECT id FROM spotify_sessions WHERE account_id = $1 AND ended_at IS NULL;",
                            account_id,
                        )
                    ]
                    if open_ids:
                        if state.get("idle_since_t") is None:
                            if state.get("last_active_t"):
                                state["idle_since_t"] = state["last_active_t"]
                            else:
                                # Nothing seen since startup: ask the DB when music last played
                                activity = [
                                    await queries.get_session_last_activity(
                                        db_pool, sid
                                    )
                                    for sid in open_ids
                                ]
                                activity = [a.timestamp() for a in activity if a]
                                state["idle_since_t"] = (
                                    max(activity) if activity else now_t
                                )
                        idle_for = now_t - state["idle_since_t"]
                        if idle_for >= SESSION_GRACE_SECONDS:
                            ended_at = datetime.fromtimestamp(
                                state["idle_since_t"], timezone.utc
                            )
                            await close_open_sessions(
                                db_pool, account_id, name, open_ids, ended_at
                            )
                            state["active_session_id"] = None
                            state["session_start_t"] = None
                            state["last_active_t"] = None
                            await update_account_statistics(db_pool, account_id)
                            state["last_stats_update"] = now_t
                        else:
                            print(
                                f"[BG] Account '{name}' | Paused {int(idle_for)}s, keeping session open "
                                f"({int(SESSION_GRACE_SECONDS - idle_for)}s until it ends)"
                            )
                    elif (
                        now_t - state["last_stats_update"] >= IDLE_STATS_REFRESH_SECONDS
                    ):
                        # Recompute so the day streak resets/advances even while nothing plays
                        await update_account_statistics(db_pool, account_id)
                        state["last_stats_update"] = now_t

                # 5b. Active Music Room queue auto-advance & skip-vote reset
                try:
                    room = await room_queries.get_active_room_by_owner(db_pool, user_id)
                    if room:
                        if track_changed and is_playing and track_id:
                            await room_queries.clear_skip_votes(db_pool, room["id"])
                            await db_pool.execute(
                                "UPDATE rooms SET current_track_id = $2, updated_at = NOW() WHERE id = $1;",
                                room["id"],
                                track_id,
                            )
                        over = room_player.song_is_over(
                            playback,
                            {
                                "is_playing": state["last_is_playing"],
                                "progress_ms": state["last_progress_ms"],
                                "duration_ms": state["last_duration_ms"],
                                "seen_at": state["last_active_t"],
                            },
                        )
                        if not over:
                            state["room_advanced"] = False
                        elif not state["room_advanced"]:
                            current_ids = (
                                room_player.track_ids(playback)
                                if is_playing
                                else state["last_track_ids"]
                            )
                            result = await room_player.play_next(
                                db_pool, room, token, playback, current_ids
                            )
                            if result and result["status"] == "success":
                                # Spotify may report the old song for another poll
                                state["room_advanced"] = True
                                print(f"[BG] Room '{room['code']}' | Now playing: {result['now']}")
                            elif result:
                                print(f"[BG] Room '{room['code']}' | Could not play next: {result['message']}")
                except Exception as room_err:
                    print(f"[BG] Room auto-advance error for {name}: {room_err}")

                # 6. Discord profile widget sync (on song/state change, otherwise once a minute)
                should_sync_widget = widget_sync_due(
                    state, track_changed or state["last_is_playing"] != is_playing, now_t
                )

                if should_sync_widget:
                    discord_acc = await db_pool.fetchrow(
                        "SELECT id, provider_user_id FROM oauth_accounts WHERE user_id = $1 AND provider = 'discord';",
                        user_id,
                    )
                    if discord_acc:
                        discord_token = await get_valid_discord_token_by_account_id(
                            db_pool, discord_acc["id"]
                        )
                        if discord_token:
                            now_playing = (
                                {
                                    "title": track_name,
                                    "artist": artist_name,
                                    "cover": album_cover,
                                }
                                if is_playing and item and track_id
                                else None
                            )
                            widget_payload = await build_widget_payload(
                                db_pool, account_id, now_playing
                            )

                            success = await sync_widget(
                                state,
                                now_t,
                                discord_token,
                                discord_acc["provider_user_id"],
                                widget_payload,
                            )
                            if success:
                                print(
                                    f"[BG] Account '{name}' | Successfully synced Discord Profile Widget (Song: {track_name})"
                                )

                # Update state for next cycle
                state["last_track_id"] = track_id
                if (
                    not is_playing
                    or track_changed
                    or inc_sec > 0
                    or (is_playing and progress_ms < state["last_progress_ms"])
                ):
                    state["last_progress_ms"] = progress_ms if is_playing else 0
                state["last_is_playing"] = is_playing
                state["last_duration_ms"] = duration_ms if is_playing and track_id else 0
                state["last_track_ids"] = room_player.track_ids(playback)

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
