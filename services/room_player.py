"""Decides what a music room plays next.

Room songs come first. Playing one replaces whatever the host had on, so that playlist is
remembered and picked up again (shuffled) once the room queue runs out. If there is nothing
to go back to, a random mix from the host's listening history plays instead.
"""
import json
import time

import db.queries as queries
import db.room_queries as room_queries
import services.spotify as spotify_service

NEAR_END_MS = 5000  # the tracker polls every ~5s, so this is the last poll of a song


def _resume_key(room: dict) -> str:
    return f"room_resume:{room['id']}"


def track_ids(playback: dict | None) -> list[str]:
    """Ids of the current track, including the original when Spotify swapped in a regional copy."""
    item = (playback or {}).get("item") or {}
    ids = [item.get("id"), (item.get("linked_from") or {}).get("id")]
    return [i for i in ids if i]


def song_is_over(playback: dict | None, last: dict) -> bool:
    """True when the current song is about to end or just ended, but not when it was paused.

    last describes the previous poll: is_playing, progress_ms, duration_ms, seen_at.
    """
    item = (playback or {}).get("item") or {}
    progress = (playback or {}).get("progress_ms") or 0
    duration = item.get("duration_ms") or 0
    if playback and playback.get("is_playing"):
        return duration > 0 and duration - progress <= NEAR_END_MS
    if not last.get("is_playing") or not last.get("duration_ms"):
        return False
    if 0 < progress < duration - NEAR_END_MS:
        return False  # paused partway through
    elapsed_ms = (time.time() - (last.get("seen_at") or time.time())) * 1000
    # The last poll before the end can be almost two intervals old, so allow for both
    return (last.get("progress_ms") or 0) + elapsed_ms >= last["duration_ms"] - 2 * NEAR_END_MS


async def remember_host_music(db_pool, room: dict, token: str, playback: dict | None):
    """Saves the host's playlist/album before a room song replaces it (room songs have none)."""
    context = ((playback or {}).get("context") or {}).get("uri")
    if not context:
        return
    upcoming = (await spotify_service.get_player_state(token))["queue"]
    saved = {"context": context, "next": upcoming[0]["uri"] if upcoming else None}
    await queries.set_app_state(db_pool, _resume_key(room), json.dumps(saved))


async def _resume_host_music(db_pool, room: dict, token: str) -> dict:
    options = []
    saved = json.loads(await queries.get_app_state(db_pool, _resume_key(room)) or "{}")
    if saved.get("context"):
        context = {"context_uri": saved["context"]}
        if saved.get("next"):
            # Continue where the host left off. Rejected if that song isn't in the playlist.
            options.append({**context, "offset": {"uri": saved["next"]}})
        options.append(context)
    history = await room_queries.get_random_history_uris(db_pool, room["owner_user_id"])
    if history:
        options.append({"uris": history})

    result = {"status": "error", "message": "The room queue is empty and there is nothing to go back to."}
    if options:
        await spotify_service.enable_shuffle(token)
    for body in options:
        result = await spotify_service.start_playback(token, body)
        if result["status"] == "success":
            await room_queries.finish_room_track(db_pool, room["id"])
            return {**result, "now": "the host's playlist" if "context_uri" in body else "a random mix"}
    return result


async def play_next(db_pool, room: dict, token: str, playback: dict | None, current_ids: list[str]) -> dict | None:
    """Plays the next room song, or the host's music after the last one.

    Returns None when the room has nothing to do with what is playing, so Spotify carries on.
    """
    nxt = await room_queries.pop_next_room_track(db_pool, room["id"])
    if nxt:
        await remember_host_music(db_pool, room, token, playback)
        result = await spotify_service.play_track_uri(token, nxt["track_uri"])
        if result["status"] != "success":
            # Playback never started, so don't lose the song
            await room_queries.requeue_room_track(db_pool, nxt["id"])
        return {**result, "now": nxt["track_name"]}
    if await room_queries.is_room_track_playing(db_pool, room["id"], current_ids):
        return await _resume_host_music(db_pool, room, token)
    return None
