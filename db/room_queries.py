from datetime import datetime, timezone


async def create_room(
    pool,
    owner_user_id,
    code: str,
    name: str,
    password_hash: str,
    cooldown_seconds: int = 30,
    vote_threshold: int = 2,
):
    """Deactivates any previous active room for this owner and creates a new room."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                "UPDATE rooms SET is_active = FALSE, updated_at = NOW() WHERE owner_user_id = $1 AND is_active = TRUE;",
                owner_user_id,
            )
            row = await conn.fetchrow(
                """
                INSERT INTO rooms (code, owner_user_id, name, password_hash, cooldown_seconds, vote_threshold)
                VALUES ($1, $2, $3, $4, $5, $6)
                RETURNING id, code, owner_user_id, name, cooldown_seconds, vote_threshold, is_active, created_at;
                """,
                code.upper(),
                owner_user_id,
                name,
                password_hash,
                cooldown_seconds,
                vote_threshold,
            )
            return dict(row) if row else None


async def get_active_room_by_owner(pool, owner_user_id):
    """Returns the active room owned by user_uuid, or None."""
    if not pool or not owner_user_id:
        return None
    row = await pool.fetchrow(
        """
        SELECT id, code, owner_user_id, name, cooldown_seconds, vote_threshold, is_active, current_track_id, created_at
        FROM rooms
        WHERE owner_user_id = $1 AND is_active = TRUE
        ORDER BY created_at DESC LIMIT 1;
        """,
        owner_user_id,
    )
    return dict(row) if row else None


async def get_active_room_by_code(pool, code: str):
    """Returns the active room matching code (case-insensitive), including password_hash."""
    if not pool or not code:
        return None
    row = await pool.fetchrow(
        """
        SELECT r.id, r.code, r.owner_user_id, r.name, r.password_hash, r.cooldown_seconds,
               r.vote_threshold, r.is_active, r.current_track_id, r.created_at,
               a.display_name AS owner_name
        FROM rooms r
        LEFT JOIN oauth_accounts a ON a.user_id = r.owner_user_id AND a.provider = 'spotify'
        WHERE r.code = $1 AND r.is_active = TRUE;
        """,
        code.strip().upper(),
    )
    return dict(row) if row else None


async def close_room(pool, room_id, owner_user_id):
    """Closes an active room owned by owner_user_id."""
    await pool.execute(
        "UPDATE rooms SET is_active = FALSE, updated_at = NOW() WHERE id = $1 AND owner_user_id = $2;",
        room_id,
        owner_user_id,
    )


async def get_room_queue(pool, room_id, voter_id: str | None = None):
    """Returns queued tracks ordered by position with remove-vote counts."""
    rows = await pool.fetch(
        """
        SELECT q.id, q.track_id, q.track_uri, q.track_name, q.artist_name, q.album_cover,
               q.duration_ms, q.added_by_id, q.added_by_name, q.position, q.status, q.created_at,
               COALESCE(v.cnt, 0) AS remove_votes,
               COALESCE(uv.has_voted, FALSE) AS user_voted_remove
        FROM room_queue q
        LEFT JOIN (
            SELECT target_id, COUNT(*) AS cnt
            FROM room_votes
            WHERE room_id = $1 AND target_type = 'remove'
            GROUP BY target_id
        ) v ON v.target_id = q.id::text
        LEFT JOIN (
            SELECT target_id, TRUE AS has_voted
            FROM room_votes
            WHERE room_id = $1 AND target_type = 'remove' AND voter_id = $2
        ) uv ON uv.target_id = q.id::text
        WHERE q.room_id = $1 AND q.status = 'queued'
        ORDER BY q.position ASC, q.created_at ASC;
        """,
        room_id,
        voter_id or "",
    )
    result = []
    for r in rows:
        d = dict(r)
        d["id"] = str(d["id"])
        d["created_at"] = d["created_at"].isoformat() if d.get("created_at") else None
        result.append(d)
    return result


async def add_to_room_queue(
    pool,
    room_id,
    track_id: str,
    track_uri: str,
    track_name: str,
    artist_name: str,
    album_cover: str | None,
    duration_ms: int,
    added_by_id: str,
    added_by_name: str,
):
    """Appends a track to the end of the room's queued playlist."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            next_pos = await conn.fetchval(
                "SELECT COALESCE(MAX(position), 0) + 1 FROM room_queue WHERE room_id = $1 AND status = 'queued';",
                room_id,
            )
            row = await conn.fetchrow(
                """
                INSERT INTO room_queue (
                    room_id, track_id, track_uri, track_name, artist_name,
                    album_cover, duration_ms, added_by_id, added_by_name, position, status
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 'queued')
                RETURNING id, track_id, track_uri, track_name, artist_name, album_cover, duration_ms, added_by_name, position;
                """,
                room_id,
                track_id,
                track_uri,
                track_name,
                artist_name,
                album_cover,
                duration_ms,
                added_by_id,
                added_by_name,
                next_pos,
            )
            return dict(row) if row else None


async def add_many_to_room_queue(pool, room_id, tracks: list[dict], added_by_id: str, added_by_name: str):
    """Appends several tracks, in order, to the end of the room queue."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            last_pos = await conn.fetchval(
                "SELECT COALESCE(MAX(position), 0) FROM room_queue WHERE room_id = $1 AND status = 'queued';",
                room_id,
            )
            await conn.executemany(
                """
                INSERT INTO room_queue (
                    room_id, track_id, track_uri, track_name, artist_name,
                    album_cover, duration_ms, added_by_id, added_by_name, position, status
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 'queued');
                """,
                [
                    (
                        room_id, t["track_id"], t["track_uri"], t["track_name"], t["artist_name"],
                        t["album_cover"], t["duration_ms"], added_by_id, added_by_name, pos,
                    )
                    for pos, t in enumerate(tracks, last_pos + 1)
                ],
            )


async def remove_from_room_queue(pool, room_id, item_id):
    """Marks a queued track as removed and cleans up its remove votes."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                "UPDATE room_queue SET status = 'removed' WHERE id = $1 AND room_id = $2 AND status = 'queued';",
                item_id,
                room_id,
            )
            await conn.execute(
                "DELETE FROM room_votes WHERE room_id = $1 AND target_type = 'remove' AND target_id = $2;",
                room_id,
                str(item_id),
            )


async def move_room_queue_item(pool, room_id, item_id, direction: str) -> bool:
    """Moves a queued item up or down by swapping positions with its neighbor."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            rows = await conn.fetch(
                """
                SELECT id, position FROM room_queue
                WHERE room_id = $1 AND status = 'queued'
                ORDER BY position ASC, created_at ASC;
                """,
                room_id,
            )
            idx = next((i for i, r in enumerate(rows) if str(r["id"]) == str(item_id)), None)
            if idx is None:
                return False
            swap_idx = idx - 1 if direction == "up" else idx + 1
            if swap_idx < 0 or swap_idx >= len(rows):
                return False

            # Normalize positions first to avoid ties, then swap
            ordered = [r["id"] for r in rows]
            ordered[idx], ordered[swap_idx] = ordered[swap_idx], ordered[idx]
            for pos, qid in enumerate(ordered, 1):
                await conn.execute(
                    "UPDATE room_queue SET position = $1 WHERE id = $2;",
                    pos,
                    qid,
                )
            return True


async def reorder_room_queue(pool, room_id, ordered_ids: list[str]):
    """Sets explicit positions for queued items in a room."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            for pos, qid in enumerate(ordered_ids, 1):
                await conn.execute(
                    "UPDATE room_queue SET position = $1 WHERE id = $2 AND room_id = $3 AND status = 'queued';",
                    pos,
                    qid,
                    room_id,
                )


async def pop_next_room_track(pool, room_id):
    """Moves the next queued item to playing (and the previous one to played), and clears skip votes."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            nxt = await conn.fetchrow(
                """
                SELECT id, track_id, track_uri, track_name, artist_name, album_cover, duration_ms, added_by_name
                FROM room_queue
                WHERE room_id = $1 AND status = 'queued'
                ORDER BY position ASC, created_at ASC
                LIMIT 1;
                """,
                room_id,
            )
            if nxt:
                await conn.execute(
                    "UPDATE room_queue SET status = 'played' WHERE room_id = $1 AND status = 'playing';",
                    room_id,
                )
                await conn.execute(
                    "UPDATE room_queue SET status = 'playing' WHERE id = $1;",
                    nxt["id"],
                )
                await conn.execute(
                    "UPDATE rooms SET current_track_id = $2, updated_at = NOW() WHERE id = $1;",
                    room_id,
                    nxt["track_id"],
                )
            await conn.execute(
                "DELETE FROM room_votes WHERE room_id = $1 AND target_type = 'skip';",
                room_id,
            )
            return dict(nxt) if nxt else None


async def requeue_room_track(pool, item_id):
    """Puts a popped track back in the queue (it keeps its position) when playback failed."""
    await pool.execute(
        "UPDATE room_queue SET status = 'queued' WHERE id = $1 AND status = 'playing';",
        item_id,
    )


async def finish_room_track(pool, room_id):
    """Marks the current room track as played."""
    await pool.execute(
        "UPDATE room_queue SET status = 'played' WHERE room_id = $1 AND status = 'playing';",
        room_id,
    )


async def is_room_track_playing(pool, room_id, track_ids: list[str]) -> bool:
    """True if one of these Spotify track ids is the song this room last started."""
    return await pool.fetchval(
        """
        SELECT EXISTS (
            SELECT 1 FROM room_queue
            WHERE room_id = $1 AND status = 'playing' AND track_id = ANY($2::text[])
        );
        """,
        room_id,
        track_ids,
    )


async def get_random_history_uris(pool, user_id, limit: int = 50) -> list[str]:
    """Random distinct tracks from the user's listening history, as Spotify URIs."""
    rows = await pool.fetch(
        """
        SELECT track_id FROM (
            SELECT DISTINCT h.track_id
            FROM spotify_history h
            JOIN oauth_accounts a ON a.id = h.account_id
            WHERE a.user_id = $1 AND a.provider = 'spotify'
        ) t
        ORDER BY random() LIMIT $2;
        """,
        user_id,
        limit,
    )
    return [f"spotify:track:{r['track_id']}" for r in rows]


async def clear_skip_votes(pool, room_id):
    await pool.execute(
        "DELETE FROM room_votes WHERE room_id = $1 AND target_type = 'skip';",
        room_id,
    )


async def check_cooldown(pool, room_id, participant_id: str, cooldown_seconds: int) -> tuple[bool, int]:
    """Checks if participant is off cooldown. Returns (allowed, retry_after_seconds)."""
    if cooldown_seconds <= 0:
        return True, 0
    last_added = await pool.fetchval(
        "SELECT last_added_at FROM room_cooldowns WHERE room_id = $1 AND participant_id = $2;",
        room_id,
        participant_id,
    )
    if not last_added:
        return True, 0
    elapsed = (datetime.now(timezone.utc) - last_added).total_seconds()
    if elapsed >= cooldown_seconds:
        return True, 0
    return False, max(1, int(cooldown_seconds - elapsed + 0.999))


async def record_cooldown(pool, room_id, participant_id: str):
    await pool.execute(
        """
        INSERT INTO room_cooldowns (room_id, participant_id, last_added_at)
        VALUES ($1, $2, NOW())
        ON CONFLICT (room_id, participant_id)
        DO UPDATE SET last_added_at = NOW();
        """,
        room_id,
        participant_id,
    )


async def cast_vote(pool, room_id, target_type: str, target_id: str, voter_id: str) -> tuple[bool, int]:
    """Records a vote (idempotent per voter/target). Returns (newly_voted, total_count)."""
    res = await pool.execute(
        """
        INSERT INTO room_votes (room_id, target_type, target_id, voter_id)
        VALUES ($1, $2, $3, $4)
        ON CONFLICT (room_id, target_type, target_id, voter_id) DO NOTHING;
        """,
        room_id,
        target_type,
        target_id,
        voter_id,
    )
    count = await pool.fetchval(
        "SELECT COUNT(*) FROM room_votes WHERE room_id = $1 AND target_type = $2 AND target_id = $3;",
        room_id,
        target_type,
        target_id,
    )
    newly_voted = res.endswith("1")
    return newly_voted, int(count or 0)


async def get_skip_vote_status(pool, room_id, target_id: str, voter_id: str | None = None) -> tuple[int, bool]:
    """Returns (skip_vote_count, user_voted)."""
    count = await pool.fetchval(
        "SELECT COUNT(*) FROM room_votes WHERE room_id = $1 AND target_type = 'skip' AND target_id = $2;",
        room_id,
        target_id,
    )
    has_voted = False
    if voter_id:
        has_voted = bool(
            await pool.fetchval(
                "SELECT 1 FROM room_votes WHERE room_id = $1 AND target_type = 'skip' AND target_id = $2 AND voter_id = $3;",
                room_id,
                target_id,
                voter_id,
            )
        )
    return int(count or 0), has_voted


async def touch_room_participant(
    pool, room_id, participant_id: str, display_name: str, is_owner: bool
):
    """Records or updates a participant's presence in the room."""
    await pool.execute(
        """
        INSERT INTO room_participants (room_id, participant_id, display_name, is_owner, last_seen_at)
        VALUES ($1, $2, $3, $4, NOW())
        ON CONFLICT (room_id, participant_id)
        DO UPDATE SET display_name = EXCLUDED.display_name, is_owner = EXCLUDED.is_owner, last_seen_at = NOW();
        """,
        room_id,
        participant_id,
        display_name or "Guest",
        is_owner,
    )


async def get_room_participants(pool, room_id) -> list[dict]:
    """Returns participants active in the room within the last 2 minutes."""
    rows = await pool.fetch(
        """
        SELECT participant_id, display_name, is_owner, last_seen_at
        FROM room_participants
        WHERE room_id = $1 AND last_seen_at > NOW() - INTERVAL '2 minutes'
        ORDER BY is_owner DESC, display_name ASC;
        """,
        room_id,
    )
    return [
        {
            "participant_id": r["participant_id"],
            "display_name": r["display_name"],
            "is_owner": bool(r["is_owner"]),
        }
        for r in rows
    ]
