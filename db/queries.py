from security.encryption import encrypt_token, decrypt_token

async def upsert_user(pool, discord_user_id: int):
    """Inserts or updates a user by Discord ID and returns the internal UUID."""
    user_row = await pool.fetchrow(
        """
        INSERT INTO users (discord_user_id)
        VALUES ($1)
        ON CONFLICT (discord_user_id)
        DO UPDATE SET updated_at = NOW()
        RETURNING id;
        """,
        discord_user_id
    )
    return user_row["id"] if user_row else None

async def upsert_oauth_account(pool, user_id, provider: str, provider_user_id: str, display_name: str, avatar_url: str, is_premium: bool | None = None):
    """Inserts or updates an OAuth account linked to a user UUID and returns account ID."""
    account_row = await pool.fetchrow(
        """
        INSERT INTO oauth_accounts (user_id, provider, provider_user_id, display_name, avatar_url, is_premium)
        VALUES ($1, $2, $3, $4, $5, $6)
        ON CONFLICT (provider, provider_user_id)
        DO UPDATE SET
            display_name = EXCLUDED.display_name,
            avatar_url = EXCLUDED.avatar_url,
            is_premium = COALESCE(EXCLUDED.is_premium, oauth_accounts.is_premium),
            updated_at = NOW()
        RETURNING id;
        """,
        user_id, provider, provider_user_id, display_name, avatar_url, is_premium
    )
    return account_row["id"] if account_row else None

async def update_spotify_premium_status(pool, account_id, is_premium: bool):
    """Updates cached Spotify Premium status for an oauth_account."""
    await pool.execute(
        "UPDATE oauth_accounts SET is_premium = $2, updated_at = NOW() WHERE id = $1;",
        account_id, is_premium
    )

async def upsert_oauth_tokens(pool, account_id, access_token: str, refresh_token: str, expires_at):
    """Encrypts and inserts/updates access and refresh tokens for an OAuth account."""
    enc_access = encrypt_token(access_token)
    enc_refresh = encrypt_token(refresh_token) if refresh_token else None

    await pool.execute(
        """
        INSERT INTO oauth_tokens (account_id, access_token, refresh_token, expires_at)
        VALUES ($1, $2, $3, $4)
        ON CONFLICT (account_id)
        DO UPDATE SET access_token = EXCLUDED.access_token, refresh_token = EXCLUDED.refresh_token, expires_at = EXCLUDED.expires_at, updated_at = NOW();
        """,
        account_id, enc_access, enc_refresh, expires_at
    )

async def get_oauth_account(pool, user_id, provider: str):
    """Fetches an OAuth account and its decrypted tokens for a given user and provider."""
    if not pool:
        return None
    row = await pool.fetchrow(
        """
        SELECT a.id, a.provider_user_id, a.display_name, a.avatar_url, a.is_premium, t.access_token, t.refresh_token, t.expires_at
        FROM oauth_accounts a
        JOIN oauth_tokens t ON a.id = t.account_id
        WHERE a.user_id = $1 AND a.provider = $2;
        """,
        user_id, provider
    )
    if not row:
        return None
    
    res = dict(row)
    res["access_token"] = decrypt_token(res["access_token"])
    if res["refresh_token"]:
        res["refresh_token"] = decrypt_token(res["refresh_token"])
    return res

async def get_account_token_info(pool, user_id, provider: str):
    """Fetches account ID, decrypted tokens, and expiry for token validation/refresh."""
    if not pool:
        return None
    row = await pool.fetchrow(
        """
        SELECT a.id, t.access_token, t.refresh_token, t.expires_at
        FROM oauth_accounts a
        JOIN oauth_tokens t ON a.id = t.account_id
        WHERE a.user_id = $1 AND a.provider = $2;
        """,
        user_id, provider
    )
    if not row:
        return None
    
    res = dict(row)
    res["access_token"] = decrypt_token(res["access_token"])
    if res["refresh_token"]:
        res["refresh_token"] = decrypt_token(res["refresh_token"])
    return res

async def update_oauth_tokens(pool, account_id, access_token: str, refresh_token: str, expires_at):
    """Encrypts and updates tokens after a refresh operation."""
    enc_access = encrypt_token(access_token)
    enc_refresh = encrypt_token(refresh_token) if refresh_token else None

    if enc_refresh:
        await pool.execute(
            """
            UPDATE oauth_tokens
            SET access_token = $1, refresh_token = $2, expires_at = $3, updated_at = NOW()
            WHERE account_id = $4;
            """,
            enc_access, enc_refresh, expires_at, account_id
        )
    else:
        await pool.execute(
            """
            UPDATE oauth_tokens
            SET access_token = $1, expires_at = $2, updated_at = NOW()
            WHERE account_id = $3;
            """,
            enc_access, expires_at, account_id
        )

async def get_spotify_stats(pool, account_id):
    """Fetches cached Spotify statistics with track and artist joins."""
    if not pool or not account_id:
        return None
    try:
        stats = await pool.fetchrow(
            """
            SELECT s.account_id,
                   (COALESCE(s.total_listening_seconds, 0) + COALESCE((SELECT SUM(duration_seconds) FROM spotify_sessions WHERE account_id = s.account_id AND ended_at IS NULL), 0)) AS total_listening_seconds,
                   s.total_plays,
                   s.favorite_track_id,
                   s.favorite_track_plays,
                   s.favorite_artist_id,
                   s.favorite_artist_plays,
                   s.favorite_genre,
                   s.songs_explored,
                   s.longest_session_seconds,
                   s.current_streak,
                   s.longest_streak,
                   s.updated_at,
                   t.name AS track_name, t.album_cover AS track_cover,
                   art.name AS artist_name, art.image_url AS artist_image,
                   -- Fallback picture for the favorite artist: cover of THEIR most-played track
                   (SELECT t2.album_cover
                      FROM spotify_history h2
                      JOIN spotify_tracks t2 ON t2.spotify_id = h2.track_id
                     WHERE h2.account_id = s.account_id AND t2.artist_id = s.favorite_artist_id
                       AND t2.album_cover IS NOT NULL
                     GROUP BY t2.spotify_id, t2.album_cover
                     ORDER BY COUNT(*) DESC LIMIT 1) AS artist_fallback_cover
            FROM spotify_statistics s
            LEFT JOIN spotify_tracks t ON s.favorite_track_id = t.spotify_id
            LEFT JOIN spotify_artists art ON s.favorite_artist_id = art.spotify_id
            WHERE s.account_id = $1;
            """,
            account_id
        )
        return dict(stats) if stats else None
    except Exception as e:
        print(f"Error fetching Spotify DB stats: {e}")
        return None


def format_duration(secs) -> str:
    """Compact duration for widget text: '45s', '12m', '1h 51m'."""
    secs = int(secs or 0)
    if secs >= 3600:
        return f"{secs // 3600}h {(secs % 3600) // 60}m"
    if secs >= 60:
        return f"{secs // 60}m"
    return f"{secs}s"

async def get_top_tracks(pool, account_id, limit: int = 3):
    """Most-played tracks from listening history: [{name, artist, cover, plays}]."""
    if not pool or not account_id:
        return []
    try:
        rows = await pool.fetch(
            """
            SELECT t.name, a.name AS artist, t.album_cover AS cover, COUNT(*) AS plays
            FROM spotify_history h
            JOIN spotify_tracks t ON t.spotify_id = h.track_id
            LEFT JOIN spotify_artists a ON a.spotify_id = t.artist_id
            WHERE h.account_id = $1
            GROUP BY t.spotify_id, t.name, t.album_cover, a.name
            ORDER BY plays DESC, MAX(h.played_at) DESC
            LIMIT $2;
            """,
            account_id, limit
        )
        return [dict(r) for r in rows]
    except Exception as e:
        print(f"Error fetching top tracks: {e}")
        return []

async def get_last_played(pool, account_id):
    """Most recent track in history: {name, artist, cover} or None."""
    if not pool or not account_id:
        return None
    try:
        row = await pool.fetchrow(
            """
            SELECT t.name, a.name AS artist, t.album_cover AS cover
            FROM spotify_history h
            JOIN spotify_tracks t ON t.spotify_id = h.track_id
            LEFT JOIN spotify_artists a ON a.spotify_id = t.artist_id
            WHERE h.account_id = $1
            ORDER BY h.played_at DESC LIMIT 1;
            """,
            account_id
        )
        return dict(row) if row else None
    except Exception as e:
        print(f"Error fetching last played: {e}")
        return None

async def get_current_session_seconds(pool, account_id) -> int:
    """Music seconds of the listening session that is open right now (0 when idle)."""
    if not pool or not account_id:
        return 0
    try:
        return int(await pool.fetchval(
            """
            SELECT COALESCE(MAX(duration_seconds), 0) FROM spotify_sessions
            WHERE account_id = $1 AND ended_at IS NULL;
            """,
            account_id
        ) or 0)
    except Exception as e:
        print(f"Error fetching current session: {e}")
        return 0

async def compute_streaks(pool, account_id, tz: str = "UTC"):
    """Returns (current_streak, longest_streak) in consecutive listening days.

    The current streak stays alive if you listened today or yesterday, so it only
    resets after a full day without music.
    """
    rows = await pool.fetch(
        """
        SELECT DISTINCT (played_at AT TIME ZONE $2)::date AS d
        FROM spotify_history WHERE account_id = $1
        ORDER BY d;
        """,
        account_id, tz
    )
    days = [r["d"] for r in rows]
    if not days:
        return 0, 0
    longest = run = 1
    for prev, cur in zip(days, days[1:]):
        run = run + 1 if (cur - prev).days == 1 else 1
        longest = max(longest, run)
    today = await pool.fetchval("SELECT (NOW() AT TIME ZONE $1)::date;", tz)
    current = 0
    if (today - days[-1]).days <= 1:
        current = 1
        for prev, cur in zip(reversed(days[:-1]), reversed(days[1:])):
            if (cur - prev).days == 1:
                current += 1
            else:
                break
    return current, longest

async def compute_favorite_genre(pool, account_id):
    """Genre with the most plays across the artists in listening history."""
    row = await pool.fetchrow(
        """
        SELECT g AS genre, COUNT(*) AS plays
        FROM spotify_history h
        JOIN spotify_tracks t ON t.spotify_id = h.track_id
        JOIN spotify_artists a ON a.spotify_id = t.artist_id,
        LATERAL unnest(a.genres) AS g
        WHERE h.account_id = $1
        GROUP BY g ORDER BY plays DESC, g LIMIT 1;
        """,
        account_id
    )
    return row["genre"] if row else None

async def get_artists_needing_enrichment(pool, account_id, limit: int = 50):
    """Artist ids never looked up on Spotify (genres IS NULL), most-played first."""
    rows = await pool.fetch(
        """
        SELECT a.spotify_id
        FROM spotify_artists a
        JOIN spotify_tracks t ON t.artist_id = a.spotify_id
        JOIN spotify_history h ON h.track_id = t.spotify_id AND h.account_id = $1
        WHERE a.genres IS NULL
        GROUP BY a.spotify_id
        ORDER BY COUNT(*) DESC
        LIMIT $2;
        """,
        account_id, limit
    )
    return [r["spotify_id"] for r in rows]

async def get_session_last_activity(pool, session_id):
    """When music last played in a session: end of its latest play (or its start if empty)."""
    return await pool.fetchval(
        """
        SELECT COALESCE(
            (SELECT MAX(played_at + listened_seconds * INTERVAL '1 second')
               FROM spotify_history WHERE session_id = $1),
            (SELECT started_at FROM spotify_sessions WHERE id = $1)
        );
        """,
        session_id
    )

async def close_sessions(pool, account_id, session_ids, ended_at) -> int:
    """Closes sessions at ended_at and adds their music seconds to the lifetime total."""
    rows = await pool.fetch(
        """
        UPDATE spotify_sessions
        SET ended_at = GREATEST(started_at, $3)
        WHERE account_id = $1 AND id = ANY($2::uuid[]) AND ended_at IS NULL
        RETURNING COALESCE(duration_seconds, 0) AS duration_seconds;
        """,
        account_id, session_ids, ended_at
    )
    total = sum(r["duration_seconds"] for r in rows)
    if total > 0:
        await pool.execute(
            """
            INSERT INTO spotify_statistics (account_id, total_listening_seconds, updated_at)
            VALUES ($1, $2, NOW())
            ON CONFLICT (account_id) DO UPDATE SET
                total_listening_seconds = COALESCE(spotify_statistics.total_listening_seconds, 0) + EXCLUDED.total_listening_seconds,
                updated_at = NOW();
            """,
            account_id, total
        )
    return total

async def get_app_state(pool, key: str):
    return await pool.fetchval("SELECT value FROM app_state WHERE key = $1;", key)

async def set_app_state(pool, key: str, value: str):
    await pool.execute(
        """
        INSERT INTO app_state (key, value, updated_at) VALUES ($1, $2, NOW())
        ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = NOW();
        """,
        key, value
    )

async def save_artist_details(pool, details: dict):
    """Stores fetched image/genres and marks the artists as enriched."""
    for artist_id, info in details.items():
        await pool.execute(
            """
            UPDATE spotify_artists
            SET image_url = COALESCE($2, image_url), genres = $3, updated_at = NOW()
            WHERE spotify_id = $1;
            """,
            artist_id, info.get("image_url"), info.get("genres") or []
        )
