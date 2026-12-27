import hashlib
import secrets
from aiohttp import web
from security.session import (
    get_session_user,
    get_guest_session,
    set_guest_room_access,
    hash_room_password,
    verify_room_password,
)
from templates.pages import render_error, render_join_page
from templates.room import render_room_page
import db.queries as queries
import db.room_queries as room_queries
import services.room_player as room_player
import services.spotify as spotify_service
import services.spotify_links as spotify_links


_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _generate_room_code(length: int = 6) -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(length))


def _avatar_url(room_id, participant_id: str) -> str:
    """A random-looking avatar that stays the same for one person in one room.

    The seed goes to an outside service, so it is a hash and never a name or id.
    Notionists artwork is CC0 (no attribution needed).
    """
    seed = hashlib.sha256(f"{room_id}:{participant_id}".encode()).hexdigest()[:16]
    return (
        f"https://api.dicebear.com/9.x/notionists/svg?seed={seed}"
        "&backgroundColor=b6e3f4,c0aede,d1d4f9,ffd5dc,ffdfbf"
    )


def _resolve_participant(request: web.Request, room: dict) -> tuple[str | None, str | None, bool]:
    """Returns (participant_id, display_name, is_owner) if authorized for the room."""
    user_uuid = get_session_user(request)
    if user_uuid and str(user_uuid) == str(room["owner_user_id"]):
        return f"user:{user_uuid}", room.get("owner_name") or "Room Owner", True

    guest = get_guest_session(request)
    code = room["code"].upper()
    if guest.get("guest_id") and code in guest.get("rooms", {}):
        return f"guest:{guest['guest_id']}", guest["rooms"][code], False

    return None, None, False


async def _skip_or_play_next(db_pool, room: dict, owner_token: str) -> dict:
    """Plays the next room song, goes back to the host's music, or skips on Spotify."""
    playback = await spotify_service.get_playback(owner_token)
    result = await room_player.play_next(
        db_pool, room, owner_token, playback, room_player.track_ids(playback)
    )
    return result or await spotify_service.skip_to_next(owner_token)


async def _build_room_state(
    db_pool, room: dict, participant_id: str, display_name: str | None, is_owner: bool
) -> dict:
    """Everything the room page shows; used for the first render and for polling."""
    await room_queries.touch_room_participant(
        db_pool, room["id"], participant_id, display_name or "Guest", is_owner
    )
    participants = await room_queries.get_room_participants(db_pool, room["id"])

    owner_token = await spotify_service.get_valid_token(db_pool, str(room["owner_user_id"]))
    if owner_token:
        player = await spotify_service.get_player_state(owner_token)
    else:
        player = {
            "playback": None,
            "queue": [],
            "notice": "The host's Spotify connection expired. The host needs to reconnect it from their dashboard.",
        }

    playback = player["playback"] or {}
    item = playback.get("item") or {}
    is_playing = bool(playback.get("is_playing") and item)
    track_id = item.get("id")
    images = (item.get("album") or {}).get("images") or item.get("images") or []

    skip_votes, user_voted_skip = (0, False)
    if track_id:
        skip_votes, user_voted_skip = await room_queries.get_skip_vote_status(
            db_pool, room["id"], track_id, participant_id
        )

    cooldown_remaining = 0
    if not is_owner:
        _, cooldown_remaining = await room_queries.check_cooldown(
            db_pool, room["id"], participant_id, room["cooldown_seconds"]
        )

    return {
        "is_owner": is_owner,
        "vote_threshold": room["vote_threshold"],
        "cooldown_seconds": room["cooldown_seconds"],
        "cooldown_remaining": cooldown_remaining,
        "skip_votes": skip_votes,
        "user_voted_skip": user_voted_skip,
        "participants": [
            {
                "display_name": p["display_name"],
                "is_owner": p["is_owner"],
                "is_you": p["participant_id"] == participant_id,
                "avatar_url": _avatar_url(room["id"], p["participant_id"]),
            }
            for p in participants
        ],
        "playback": {
            "is_playing": is_playing,
            "track_id": track_id,
            "title": item.get("name", ""),
            "artists": ", ".join(a.get("name") or "" for a in item.get("artists") or []),
            "cover_url": images[0].get("url") if images else "",
            "progress_ms": playback.get("progress_ms") or 0,
            "duration_ms": item.get("duration_ms") or 1,
        },
        "queue": await room_queries.get_room_queue(db_pool, room["id"], participant_id),
        "spotify_queue": player["queue"],
        "spotify_notice": player["notice"],
    }


async def join_page_handler(request: web.Request):
    """Displays the standalone Join Room page (no login required)."""
    code = request.query.get("code", "").strip().upper()
    return web.Response(text=render_join_page(code=code), content_type="text/html")


async def create_room_handler(request: web.Request):
    """Creates a new music room for a Spotify Premium user."""
    user_uuid = get_session_user(request)
    if not user_uuid:
        return web.HTTPFound("/")

    db_pool = request.app.get("db_pool")
    if not db_pool or isinstance(db_pool, Exception):
        return web.Response(text=render_error("Database unavailable."), content_type="text/html", status=503)

    spotify_account = await queries.get_oauth_account(db_pool, user_uuid, "spotify")
    if not spotify_account:
        return web.Response(text=render_error("Connect your Spotify account first."), content_type="text/html", status=403)

    is_premium = spotify_account.get("is_premium")
    if not is_premium:
        token = await spotify_service.get_valid_token(db_pool, user_uuid)
        if token:
            try:
                profile = await spotify_service.fetch_profile(token)
                product = profile.get("product")
                is_premium = spotify_service.is_premium_profile(profile)
                print(f"[USER] Room create premium check | product={product!r} | is_premium={is_premium}")
                await queries.update_spotify_premium_status(db_pool, spotify_account["id"], is_premium)
            except Exception as e:
                print(f"[USER] Room create premium check failed: {e}")
                is_premium = False

    if not is_premium:
        return web.Response(
            text=render_error("A Spotify Premium account is required to host a music room."),
            content_type="text/html",
            status=403,
        )

    data = await request.post()
    password = (data.get("password") or "").strip()
    if not password:
        return web.Response(text=render_error("A room password is required."), content_type="text/html", status=400)

    room_name = (data.get("name") or "").strip() or f"{spotify_account.get('display_name') or 'Music'}'s Room"
    try:
        cooldown_seconds = max(0, min(600, int(data.get("cooldown_seconds") or 30)))
    except ValueError:
        cooldown_seconds = 30
    try:
        vote_threshold = max(1, min(20, int(data.get("vote_threshold") or 2)))
    except ValueError:
        vote_threshold = 2

    pw_hash = hash_room_password(password)

    # Retry code generation on rare collision
    room = None
    for _ in range(5):
        code = _generate_room_code(6)
        existing = await room_queries.get_active_room_by_code(db_pool, code)
        if not existing:
            room = await room_queries.create_room(
                db_pool, user_uuid, code, room_name[:60], pw_hash, cooldown_seconds, vote_threshold
            )
            break

    if not room:
        return web.Response(text=render_error("Could not generate a unique room code. Please try again."), content_type="text/html", status=500)

    return web.HTTPFound(f"/room/{room['code']}")


async def join_room_handler(request: web.Request):
    """Validates room code + password and sets a guest session cookie."""
    db_pool = request.app.get("db_pool")
    if not db_pool or isinstance(db_pool, Exception):
        return web.Response(text=render_error("Database unavailable."), content_type="text/html", status=503)

    data = await request.post()
    code = (data.get("code") or "").strip().upper()
    password = (data.get("password") or "").strip()
    nickname = (data.get("nickname") or "").strip() or "Guest"

    room = await room_queries.get_active_room_by_code(db_pool, code)
    if not room:
        return web.Response(
            text=render_join_page(code=code, error="Room not found or no longer active."),
            content_type="text/html",
            status=404,
        )

    if not verify_room_password(password, room["password_hash"]):
        return web.Response(
            text=render_join_page(code=code, room_name=room["name"], error="Incorrect room password."),
            content_type="text/html",
            status=401,
        )

    response = web.HTTPFound(f"/room/{room['code']}")
    set_guest_room_access(response, request, room["code"], nickname)
    return response


async def view_room_handler(request: web.Request):
    """Renders the room page (or password prompt if not yet joined)."""
    code = request.match_info.get("code", "").strip().upper()
    db_pool = request.app.get("db_pool")
    if not db_pool or isinstance(db_pool, Exception):
        return web.Response(text=render_error("Database unavailable."), content_type="text/html", status=503)

    room = await room_queries.get_active_room_by_code(db_pool, code)
    if not room:
        return web.Response(
            text=render_join_page(code=code, error="Room not found or has been closed."),
            content_type="text/html",
            status=404,
        )

    participant_id, display_name, is_owner = _resolve_participant(request, room)
    if not participant_id:
        return web.Response(
            text=render_join_page(code=room["code"], room_name=room["name"]),
            content_type="text/html",
        )

    state = await _build_room_state(db_pool, room, participant_id, display_name, is_owner)
    return web.Response(
        text=render_room_page(room, is_owner, state), content_type="text/html"
    )


async def room_state_handler(request: web.Request):
    """JSON polling endpoint for live room playback, queue, votes, and cooldown."""
    code = request.match_info.get("code", "").strip().upper()
    db_pool = request.app.get("db_pool")
    if not db_pool or isinstance(db_pool, Exception):
        return web.json_response({"error": "Database unavailable"}, status=503)

    room = await room_queries.get_active_room_by_code(db_pool, code)
    if not room:
        return web.json_response({"error": "Room closed", "closed": True}, status=404)

    participant_id, display_name, is_owner = _resolve_participant(request, room)
    if not participant_id:
        return web.json_response({"error": "Unauthorized"}, status=401)

    return web.json_response(
        await _build_room_state(db_pool, room, participant_id, display_name, is_owner)
    )


async def room_search_handler(request: web.Request):
    """Searches Spotify, or opens pasted song/playlist/album links, using the room owner's token."""
    code = request.match_info.get("code", "").strip().upper()
    q = request.query.get("q", "").strip()
    db_pool = request.app.get("db_pool")
    if not db_pool or isinstance(db_pool, Exception):
        return web.json_response({"error": "Database unavailable"}, status=503)

    room = await room_queries.get_active_room_by_code(db_pool, code)
    if not room:
        return web.json_response({"error": "Room not found"}, status=404)

    participant_id, _, _ = _resolve_participant(request, room)
    if not participant_id:
        return web.json_response({"error": "Unauthorized"}, status=401)

    if not q:
        return web.json_response({"tracks": []})

    owner_token = await spotify_service.get_valid_token(db_pool, str(room["owner_user_id"]))
    if not owner_token:
        return web.json_response({"error": "Host Spotify session unavailable"}, status=503)

    try:
        links = spotify_links.parse_links(q)
        if links:
            return web.json_response(await spotify_links.load_links(owner_token, links))
        tracks = await spotify_service.search_tracks(owner_token, q, limit=10)
    except spotify_service.SpotifyError as e:
        return web.json_response({"error": str(e), "retry_after": e.retry_after}, status=e.status)
    return web.json_response({"tracks": tracks})


def _read_track(body) -> dict | None:
    """Validates one track sent by the page; None if it is unusable."""
    if not isinstance(body, dict):
        return None

    def text(key):
        return str(body.get(key) or "").strip()

    try:
        duration_ms = int(body.get("duration_ms") or 0)
    except (TypeError, ValueError):
        return None
    if not text("track_id") or not text("track_name") or not text("track_uri").startswith("spotify:track:"):
        return None
    return {
        "track_id": text("track_id"),
        "track_uri": text("track_uri"),
        "track_name": text("track_name"),
        "artist_name": text("artist_name") or "Unknown Artist",
        "album_cover": text("album_cover") or None,
        "duration_ms": duration_ms,
    }


async def room_add_many_handler(request: web.Request):
    """Owner-only: queues every song from a link. Guests add one at a time so the cooldown holds."""
    code = request.match_info.get("code", "").strip().upper()
    db_pool = request.app.get("db_pool")
    if not db_pool or isinstance(db_pool, Exception):
        return web.json_response({"error": "Database unavailable"}, status=503)

    room = await room_queries.get_active_room_by_code(db_pool, code)
    if not room:
        return web.json_response({"error": "Room not found"}, status=404)

    participant_id, display_name, is_owner = _resolve_participant(request, room)
    if not is_owner:
        return web.json_response({"error": "Only the host can add a whole playlist."}, status=403)

    try:
        items = (await request.json())["tracks"]
        tracks = [_read_track(t) for t in items[: spotify_links.MAX_TRACKS]]
    except Exception:
        return web.json_response({"status": "error", "message": "Invalid JSON body"}, status=400)
    tracks = [t for t in tracks if t]
    if not tracks:
        return web.json_response({"status": "error", "message": "Missing track details"}, status=400)

    await room_queries.add_many_to_room_queue(
        db_pool, room["id"], tracks, participant_id, display_name or "Host"
    )
    return web.json_response({"status": "success", "added": len(tracks)})


async def room_add_track_handler(request: web.Request):
    """Adds a track to the room queue, enforcing per-participant cooldown for guests."""
    code = request.match_info.get("code", "").strip().upper()
    db_pool = request.app.get("db_pool")
    if not db_pool or isinstance(db_pool, Exception):
        return web.json_response({"error": "Database unavailable"}, status=503)

    room = await room_queries.get_active_room_by_code(db_pool, code)
    if not room:
        return web.json_response({"error": "Room not found"}, status=404)

    participant_id, display_name, is_owner = _resolve_participant(request, room)
    if not participant_id:
        return web.json_response({"error": "Unauthorized"}, status=401)

    if not is_owner:
        allowed, retry_after = await room_queries.check_cooldown(
            db_pool, room["id"], participant_id, room["cooldown_seconds"]
        )
        if not allowed:
            return web.json_response(
                {
                    "status": "error",
                    "message": f"Cooldown active. Please wait {retry_after}s before adding another song.",
                    "retry_after": retry_after,
                },
                status=429,
            )

    try:
        body = await request.json()
    except Exception:
        return web.json_response({"status": "error", "message": "Invalid JSON body"}, status=400)

    track = _read_track(body)
    if not track:
        return web.json_response({"status": "error", "message": "Missing track details"}, status=400)

    item = await room_queries.add_to_room_queue(
        db_pool, room["id"], **track, added_by_id=participant_id, added_by_name=display_name or "Guest"
    )
    if not is_owner:
        await room_queries.record_cooldown(db_pool, room["id"], participant_id)

    return web.json_response({
        "status": "success",
        "item_id": str(item["id"]) if item else None,
        "cooldown_seconds": 0 if is_owner else room["cooldown_seconds"],
    })


async def room_move_track_handler(request: web.Request):
    """Owner-only: moves a queued track up or down."""
    code = request.match_info.get("code", "").strip().upper()
    item_id = request.match_info.get("item_id", "").strip()
    db_pool = request.app.get("db_pool")
    room = await room_queries.get_active_room_by_code(db_pool, code) if db_pool else None
    if not room:
        return web.json_response({"error": "Room not found"}, status=404)

    _, _, is_owner = _resolve_participant(request, room)
    if not is_owner:
        return web.json_response({"error": "Only the room owner can reorder the playlist."}, status=403)

    try:
        body = await request.json()
    except Exception:
        body = {}
    direction = body.get("direction", "")
    if direction not in ("up", "down"):
        return web.json_response({"error": "Invalid direction"}, status=400)

    moved = await room_queries.move_room_queue_item(db_pool, room["id"], item_id, direction)
    return web.json_response({"status": "success" if moved else "noop"})


async def room_remove_track_handler(request: web.Request):
    """Owner-only: removes a queued track immediately."""
    code = request.match_info.get("code", "").strip().upper()
    item_id = request.match_info.get("item_id", "").strip()
    db_pool = request.app.get("db_pool")
    room = await room_queries.get_active_room_by_code(db_pool, code) if db_pool else None
    if not room:
        return web.json_response({"error": "Room not found"}, status=404)

    _, _, is_owner = _resolve_participant(request, room)
    if not is_owner:
        return web.json_response({"error": "Only the room owner can remove tracks directly."}, status=403)

    await room_queries.remove_from_room_queue(db_pool, room["id"], item_id)
    return web.json_response({"status": "success"})


async def room_play_item_handler(request: web.Request):
    """Owner-only: plays a specific queued track immediately."""
    code = request.match_info.get("code", "").strip().upper()
    item_id = request.match_info.get("item_id", "").strip()
    db_pool = request.app.get("db_pool")
    room = await room_queries.get_active_room_by_code(db_pool, code) if db_pool else None
    if not room:
        return web.json_response({"error": "Room not found"}, status=404)

    _, _, is_owner = _resolve_participant(request, room)
    if not is_owner:
        return web.json_response({"error": "Only the room owner can start playback."}, status=403)

    row = await db_pool.fetchrow(
        "SELECT id, track_id, track_uri FROM room_queue WHERE id = $1 AND room_id = $2 AND status = 'queued';",
        item_id,
        room["id"],
    )
    if not row:
        return web.json_response({"error": "Track not in queue"}, status=404)

    owner_token = await spotify_service.get_valid_token(db_pool, str(room["owner_user_id"]))
    if not owner_token:
        return web.json_response({"error": "Host Spotify session unavailable"}, status=503)

    playback = await spotify_service.get_playback(owner_token)
    await room_player.remember_host_music(db_pool, room, owner_token, playback)
    res = await spotify_service.play_track_uri(owner_token, row["track_uri"])
    if res.get("status") == "success":
        async with db_pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute(
                    "UPDATE room_queue SET status = 'played' WHERE room_id = $1 AND status = 'playing';",
                    room["id"],
                )
                await conn.execute(
                    "UPDATE room_queue SET status = 'playing' WHERE id = $1;",
                    row["id"],
                )
                await conn.execute(
                    "UPDATE rooms SET current_track_id = $2, updated_at = NOW() WHERE id = $1;",
                    room["id"],
                    row["track_id"],
                )
        await room_queries.clear_skip_votes(db_pool, room["id"])
    return web.json_response(res)


async def room_owner_skip_handler(request: web.Request):
    """Owner-only: skips the currently playing track immediately."""
    code = request.match_info.get("code", "").strip().upper()
    db_pool = request.app.get("db_pool")
    room = await room_queries.get_active_room_by_code(db_pool, code) if db_pool else None
    if not room:
        return web.json_response({"error": "Room not found"}, status=404)

    _, _, is_owner = _resolve_participant(request, room)
    if not is_owner:
        return web.json_response({"error": "Only the room owner can skip directly."}, status=403)

    owner_token = await spotify_service.get_valid_token(db_pool, str(room["owner_user_id"]))
    if not owner_token:
        return web.json_response({"error": "Host Spotify session unavailable"}, status=503)

    res = await _skip_or_play_next(db_pool, room, owner_token)
    return web.json_response(res)


async def room_vote_skip_handler(request: web.Request):
    """Participant: votes to skip the currently playing track."""
    code = request.match_info.get("code", "").strip().upper()
    db_pool = request.app.get("db_pool")
    room = await room_queries.get_active_room_by_code(db_pool, code) if db_pool else None
    if not room:
        return web.json_response({"error": "Room not found"}, status=404)

    participant_id, _, _ = _resolve_participant(request, room)
    if not participant_id:
        return web.json_response({"error": "Unauthorized"}, status=401)

    owner_token = await spotify_service.get_valid_token(db_pool, str(room["owner_user_id"]))
    if not owner_token:
        return web.json_response({"error": "Host Spotify session unavailable"}, status=503)

    playback = await spotify_service.get_playback(owner_token)
    if not playback or not playback.get("is_playing") or not (playback.get("item") or {}).get("id"):
        return web.json_response({"status": "error", "message": "Nothing is currently playing."}, status=400)

    target_id = playback["item"]["id"]
    _, count = await room_queries.cast_vote(db_pool, room["id"], "skip", target_id, participant_id)

    skipped = False
    if count >= room["vote_threshold"]:
        res = await _skip_or_play_next(db_pool, room, owner_token)
        skipped = (res.get("status") == "success")

    return web.json_response({
        "status": "success",
        "skipped": skipped,
        "votes": count,
        "threshold": room["vote_threshold"],
    })


async def room_vote_remove_handler(request: web.Request):
    """Participant: votes to remove a queued track from the list."""
    code = request.match_info.get("code", "").strip().upper()
    item_id = request.match_info.get("item_id", "").strip()
    db_pool = request.app.get("db_pool")
    room = await room_queries.get_active_room_by_code(db_pool, code) if db_pool else None
    if not room:
        return web.json_response({"error": "Room not found"}, status=404)

    participant_id, _, _ = _resolve_participant(request, room)
    if not participant_id:
        return web.json_response({"error": "Unauthorized"}, status=401)

    _, count = await room_queries.cast_vote(db_pool, room["id"], "remove", str(item_id), participant_id)
    removed = False
    if count >= room["vote_threshold"]:
        await room_queries.remove_from_room_queue(db_pool, room["id"], item_id)
        removed = True

    return web.json_response({
        "status": "success",
        "removed": removed,
        "votes": count,
        "threshold": room["vote_threshold"],
    })


async def room_close_handler(request: web.Request):
    """Owner-only: closes the active room."""
    code = request.match_info.get("code", "").strip().upper()
    db_pool = request.app.get("db_pool")
    room = await room_queries.get_active_room_by_code(db_pool, code) if db_pool else None
    if not room:
        return web.HTTPFound("/")

    _, _, is_owner = _resolve_participant(request, room)
    if not is_owner:
        return web.Response(text=render_error("Only the room owner can close this room."), content_type="text/html", status=403)

    await room_queries.close_room(db_pool, room["id"], room["owner_user_id"])
    return web.HTTPFound("/")
