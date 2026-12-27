"""Run with: python -m unittest discover -s tests"""
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import services.spotify as spotify
from services.rate_limiter import rate_limiter

TRACK = {
    "id": "t1", "uri": "spotify:track:t1", "name": "One More Time", "duration_ms": 320000,
    "artists": [{"name": "Daft Punk"}], "album": {"images": [{"url": "http://img/1"}]},
}
EPISODE = {
    "id": "e1", "uri": "spotify:episode:e1", "name": "Episode", "duration_ms": 1000,
    "images": [{"url": "http://img/e"}], "show": {"name": "Some Show"},
}


class FakeResponse:
    def __init__(self, status, body=None, headers=None):
        self.status, self.body, self.headers = status, body, headers or {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def json(self):
        return self.body

    async def text(self):
        return str(self.body)


class FakeSpotify:
    """Stands in for aiohttp.ClientSession and counts requests per endpoint."""

    def __init__(self):
        self.calls, self.routes = [], {}

    def __call__(self, *_, **__):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    def request(self, url, **_):
        path = url.split("/v1/")[1].split("?")[0]
        self.calls.append(path)
        return self.routes[path]

    get = put = post = request


QUOTA = FakeResponse(429, {"error": {"reason": "QUOTA_EXCEEDED"}}, {"Retry-After": "1291"})


class SpotifyPlayerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        rate_limiter._cooldowns.clear()
        getattr(spotify, "_players", {}).clear()
        self.api = FakeSpotify()
        self.api.routes = {
            "search": FakeResponse(200, {"tracks": {"items": [TRACK]}}),
            "me/player/currently-playing": FakeResponse(
                200, {"is_playing": True, "progress_ms": 1000, "item": TRACK}),
            "me/player/queue": FakeResponse(200, {"queue": [TRACK, None, EPISODE]}),
            "me/player/next": FakeResponse(204),
        }
        p = patch.object(spotify, "ClientSession", self.api)
        p.start()
        self.addCleanup(p.stop)

    async def test_search_works_while_player_is_rate_limited(self):
        self.api.routes["me/player/currently-playing"] = QUOTA
        await spotify.fetch_currently_playing("tok")
        self.assertEqual(len(await spotify.search_tracks("tok", "daft punk")), 1)

    async def test_search_failure_is_reported_not_shown_as_empty(self):
        self.api.routes["search"] = FakeResponse(403, "nope")
        with self.assertRaises(spotify.SpotifyError):
            await spotify.search_tracks("tok", "daft punk")

    async def test_many_viewers_share_one_request(self):
        for _ in range(10):
            state = await spotify.get_player_state("tok")
        self.assertEqual(self.api.calls.count("me/player/currently-playing"), 1)
        self.assertEqual(self.api.calls.count("me/player/queue"), 1)
        self.assertIsNone(state["notice"])

    async def test_queue_handles_episodes_and_null_items(self):
        queue = (await spotify.get_player_state("tok"))["queue"]
        self.assertEqual([q["artists"] for q in queue], ["Daft Punk", "Some Show"])

    async def test_rate_limit_keeps_last_queue_and_explains(self):
        await spotify.get_player_state("tok")
        rate_limiter.record_limit("spotify_player", 1291)
        spotify.invalidate_player("tok")
        state = await spotify.get_player_state("tok")
        self.assertEqual(len(state["queue"]), 2)
        self.assertIn("22 min", state["notice"])

    async def test_skip_forces_a_fresh_read(self):
        await spotify.get_player_state("tok")
        await spotify.skip_to_next("tok")
        await spotify.get_player_state("tok")
        self.assertEqual(self.api.calls.count("me/player/queue"), 2)

    async def test_nothing_playing_is_not_an_error(self):
        self.api.routes["me/player/currently-playing"] = FakeResponse(204)
        state = await spotify.get_player_state("tok")
        self.assertIsNone(state["playback"])
        self.assertIsNone(state["notice"])

    async def _reads_per_day(self, playing_hours):
        """Runs the tracker's 5s cycle for a simulated day with a room tab open throughout."""
        clock = [1_000_000.0]
        idle = FakeResponse(204)
        playing = self.api.routes["me/player/currently-playing"]
        with patch.object(spotify.time, "time", lambda: clock[0]):
            for cycle in range(24 * 720):
                on = cycle < playing_hours * 720
                self.api.routes["me/player/currently-playing"] = playing if on else idle
                if spotify.should_poll("tok"):
                    await spotify.fetch_currently_playing("tok")
                await spotify.get_player_state("tok")
                clock[0] += 5
        return len(self.api.calls)

    async def test_a_heavy_day_stays_under_the_daily_quota(self):
        self.assertLess(await self._reads_per_day(8), 10_000)

    async def test_an_idle_day_uses_little_quota(self):
        self.assertLess(await self._reads_per_day(0), 4_000)

    async def test_pressing_play_ends_idle_polling(self):
        spotify._player("tok")["active_at"] = 0
        spotify._player("tok")["playback_checked"] = spotify.time.time()
        self.assertFalse(spotify.should_poll("tok"))
        spotify.invalidate_player("tok")
        self.assertTrue(spotify.should_poll("tok"))


if __name__ == "__main__":
    unittest.main()
