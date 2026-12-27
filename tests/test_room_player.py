"""Run with: python -m unittest discover -s tests"""
import json
import os
import sys
import time
import unittest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import services.room_player as rp

ROOM = {"id": "r1", "owner_user_id": "u1"}
OK = {"status": "success"}
FAIL = {"status": "error", "message": "no"}


def playing(progress, is_playing=True, duration=200000):
    return {"is_playing": is_playing, "progress_ms": progress, "item": {"id": "x", "duration_ms": duration}}


class SongIsOverTests(unittest.TestCase):
    def last(self, progress):
        return {"is_playing": True, "progress_ms": progress, "duration_ms": 200000, "seen_at": time.time() - 5}

    def test_near_end(self):
        self.assertTrue(rp.song_is_over(playing(196000), {}))
        self.assertFalse(rp.song_is_over(playing(100000), {}))

    def test_pausing_is_not_the_end(self):
        self.assertFalse(rp.song_is_over(playing(105000, False), self.last(100000)))
        self.assertFalse(rp.song_is_over(None, self.last(100000)))

    def test_stopped_after_finishing(self):
        self.assertTrue(rp.song_is_over(playing(0, False), self.last(194000)))
        self.assertTrue(rp.song_is_over(None, self.last(194000)))

    def test_already_stopped(self):
        self.assertFalse(rp.song_is_over(None, {"is_playing": False}))


class PlayNextTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        def mock(target, name, value):
            p = patch.object(target, name, AsyncMock(return_value=value))
            self.addCleanup(p.stop)
            return p.start()

        self.pop = mock(rp.room_queries, "pop_next_room_track", None)
        self.is_room = mock(rp.room_queries, "is_room_track_playing", True)
        self.requeue = mock(rp.room_queries, "requeue_room_track", None)
        self.finish = mock(rp.room_queries, "finish_room_track", None)
        self.history = mock(rp.room_queries, "get_random_history_uris", ["spotify:track:h"])
        self.saved = mock(rp.queries, "get_app_state", None)
        self.save = mock(rp.queries, "set_app_state", None)
        self.start = mock(rp.spotify_service, "start_playback", OK)
        self.shuffle = mock(rp.spotify_service, "enable_shuffle", None)
        mock(rp.spotify_service, "get_player_state", {"queue": [{"uri": "spotify:track:n"}]})

    async def next(self, playback=None):
        return await rp.play_next(None, ROOM, "tok", playback, ["x"])

    def bodies(self):
        return [c.args[1] for c in self.start.await_args_list]

    async def test_room_song_remembers_host_playlist(self):
        self.pop.return_value = {"id": 1, "track_uri": "spotify:track:q", "track_name": "Q"}
        await self.next({**playing(1), "context": {"uri": "spotify:playlist:p"}})
        self.assertEqual(json.loads(self.save.await_args.args[2]),
                         {"context": "spotify:playlist:p", "next": "spotify:track:n"})
        self.assertEqual(self.bodies(), [{"uris": ["spotify:track:q"]}])

    async def test_following_room_song_keeps_remembered_playlist(self):
        self.pop.return_value = {"id": 1, "track_uri": "spotify:track:q", "track_name": "Q"}
        await self.next({**playing(1), "context": None})
        self.save.assert_not_awaited()

    async def test_failed_room_song_is_requeued(self):
        self.pop.return_value = {"id": 1, "track_uri": "spotify:track:q", "track_name": "Q"}
        self.start.return_value = FAIL
        await self.next()
        self.requeue.assert_awaited_once()

    async def test_returns_to_playlist_shuffled(self):
        self.saved.return_value = '{"context": "spotify:playlist:p", "next": "spotify:track:n"}'
        self.assertEqual((await self.next())["now"], "the host's playlist")
        self.shuffle.assert_awaited_once()
        self.assertEqual(self.bodies(), [{"context_uri": "spotify:playlist:p", "offset": {"uri": "spotify:track:n"}}])

    async def test_falls_back_to_random_history(self):
        self.saved.return_value = '{"context": "spotify:playlist:gone", "next": null}'
        self.start.side_effect = [FAIL, OK]
        self.assertEqual((await self.next())["now"], "a random mix")
        self.assertEqual(self.bodies()[-1], {"uris": ["spotify:track:h"]})

    async def test_failure_keeps_room_song_current_for_a_retry(self):
        self.start.return_value = FAIL
        self.assertEqual((await self.next())["status"], "error")
        self.finish.assert_not_awaited()

    async def test_leaves_the_hosts_own_music_alone(self):
        self.is_room.return_value = False
        self.assertIsNone(await self.next())
        self.start.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
