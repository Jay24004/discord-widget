"""Run with: python -m unittest discover -s tests"""
import os
import sys
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from templates.insights import build_facts, duration, render_listening_html

TODAY = date(2026, 12, 27)


def insights(**over):
    return {
        "plays": 200, "finished": 150, "active_days": 20, "since": TODAY - timedelta(days=30), "today": TODAY,
        "seconds": 40000, "tz": "UTC", "daily": [(TODAY, 600)], "hourly": [0] * 21 + [900, 0, 0],
        "weekdays": [1, 1, 1, 1, 9, 1, 1], "this_week": 1500, "last_week": 1000, "best_day": (TODAY, 7200),
        "artists": [{"name": "<b>A</b>", "seconds": 10000, "plays": 50, "image_url": None, "cover": None}],
        "artist_count": 40, "new_songs": 5, "repeat": {"name": "S", "day": TODAY, "plays": 6}, **over,
    }


class InsightTests(unittest.TestCase):
    def test_full_history(self):
        facts = " ".join(build_facts({"longest_session_seconds": 5400}, insights()))
        for expected in ("50% more", "21:00 to 22:00", "75% of songs", "Fridays", "6 times", "1h 30m", "25% of your"):
            self.assertIn(expected, facts)

    def test_first_day_makes_no_big_claims(self):
        facts = build_facts({}, insights(plays=5, active_days=1, since=TODAY, last_week=0, artist_count=3,
                                         repeat={"name": "S", "day": TODAY, "plays": 1}))
        self.assertEqual(facts, ["You've listened to 3 artists since 27 Dec."])

    def test_names_are_escaped(self):
        self.assertNotIn("<b>A", render_listening_html({"track_name": "<b>A</b>", "favorite_track_plays": 2}, insights()))

    def test_no_history(self):
        self.assertIn("Play something", render_listening_html(None, None))

    def test_duration(self):
        self.assertEqual([duration(s) for s in (45, 600, 3700)], ["45 sec", "10 min", "1h 1m"])


if __name__ == "__main__":
    unittest.main()
