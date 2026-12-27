"""Run with: python -m unittest discover -s tests"""
import os
import sys
import unittest
from unittest.mock import patch

sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]

import services.spotify_links as links
from services.rate_limiter import rate_limiter
from services.spotify import SpotifyError
from test_spotify_player import EPISODE, TRACK, FakeResponse, FakeSpotify

A, B = "a" * 22, "b" * 22


class ParseTests(unittest.TestCase):
    def test_supported_links(self):
        for text, kind in [
            (f"https://open.spotify.com/track/{A}?si=123", "track"),
            (f"https://open.spotify.com/intl-de/album/{A}", "album"),
            (f"spotify:playlist:{A}", "playlist"),
        ]:
            self.assertEqual(links.parse_links(text), [(kind, A)])

    def test_several_links_even_without_spaces(self):
        text = f"https://open.spotify.com/track/{A}https://open.spotify.com/track/{B}"
        self.assertEqual(links.parse_links(text), [("track", A), ("track", B)])

    def test_plain_search(self):
        self.assertIsNone(links.parse_links("spotify playlist songs"))

    def test_unsupported_link_is_explained(self):
        for text in ("https://spotify.link/abc", f"https://open.spotify.com/artist/{A}"):
            with self.assertRaises(SpotifyError):
                links.parse_links(text)


class LoadTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        rate_limiter._cooldowns.clear()
        self.api = FakeSpotify()
        p = patch.object(links, "ClientSession", self.api)
        p.start()
        self.addCleanup(p.stop)

    async def test_playlist_skips_local_files_and_podcasts(self):
        self.api.routes = {
            f"playlists/{A}": FakeResponse(200, {"name": "Mix"}),
            f"playlists/{A}/items": FakeResponse(200, {"total": 4, "items": [
                {"item": TRACK}, {"item": None}, {"item": {**TRACK, "id": None}},
                {"item": {**EPISODE, "type": "episode"}}]}),
        }
        found = await links.load_links("tok", [("playlist", A)])
        self.assertEqual((found["name"], found["total"], len(found["tracks"])), ("Mix", 4, 1))

    async def test_album_tracks_get_the_album_cover(self):
        self.api.routes = {f"albums/{A}": FakeResponse(200, {
            "name": "Discovery", "images": [{"url": "cover"}],
            "tracks": {"items": [{k: v for k, v in TRACK.items() if k != "album"}]}})}
        found = await links.load_links("tok", [("album", A)])
        self.assertEqual(found["tracks"][0]["album_cover"], "cover")

    async def test_private_playlist_is_explained(self):
        self.api.routes = {f"playlists/{A}": FakeResponse(404)}
        with self.assertRaisesRegex(SpotifyError, "Private"):
            await links.load_links("tok", [("playlist", A)])


if __name__ == "__main__":
    unittest.main()
