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

async def upsert_oauth_account(pool, user_id, provider: str, provider_user_id: str, display_name: str, avatar_url: str):
    """Inserts or updates an OAuth account linked to a user UUID and returns account ID."""
    account_row = await pool.fetchrow(
        """
        INSERT INTO oauth_accounts (user_id, provider, provider_user_id, display_name, avatar_url)
        VALUES ($1, $2, $3, $4, $5)
        ON CONFLICT (provider, provider_user_id)
        DO UPDATE SET display_name = EXCLUDED.display_name, avatar_url = EXCLUDED.avatar_url, updated_at = NOW()
        RETURNING id;
        """,
        user_id, provider, provider_user_id, display_name, avatar_url
    )
    return account_row["id"] if account_row else None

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
        SELECT a.id, a.provider_user_id, a.display_name, a.avatar_url, t.access_token, t.refresh_token, t.expires_at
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
                   art.name AS artist_name, art.image_url AS artist_image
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
