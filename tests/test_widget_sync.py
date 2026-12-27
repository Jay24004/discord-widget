"""Run with: python -m unittest discover -s tests"""
import os
import sys
import unittest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import services.background as bg
from services.rate_limiter import rate_limiter


class WidgetSyncTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        rate_limiter._cooldowns.clear()
        self.addCleanup(rate_limiter._cooldowns.clear)
        self.state = {"last_widget_sync": 0.0, "widget_pending": False, "widget_not_before": 0.0, "widget_payload": None}
        p = patch.object(bg.discord_service, "update_discord_widget", AsyncMock(return_value=True))
        self.send = p.start()
        self.addCleanup(p.stop)

    async def run_for(self, seconds, payload=lambda now: {"n": now}, changed=lambda now: False):
        for now in range(1000, 1000 + seconds, 5):
            if bg.widget_sync_due(self.state, changed(now), now):
                await bg.sync_widget(self.state, now, "t", "u", payload(now))
        return self.send.await_count

    async def test_once_a_minute_when_only_stats_change(self):
        self.assertEqual(await self.run_for(600), 10)

    async def test_unchanged_payload_is_not_resent(self):
        self.assertEqual(await self.run_for(600, payload=lambda now: {"same": 1}), 1)

    async def test_rejected_account_backs_off(self):
        self.send.return_value = False
        self.assertEqual(await self.run_for(3600), 4)

    async def test_song_change_during_the_gap_is_sent_later(self):
        await self.run_for(5)
        self.assertFalse(bg.widget_sync_due(self.state, True, 1005))
        self.assertTrue(bg.widget_sync_due(self.state, False, 1015))

    async def test_rate_limit_waits_only_as_long_as_discord_asks(self):
        async def limited(*_):
            rate_limiter.record_limit("discord_widget", 55)
            return False
        self.send.side_effect = limited
        await bg.sync_widget(self.state, 1000, "t", "u", {"a": 1})
        self.assertAlmostEqual(self.state["widget_not_before"], 1055, delta=1)


if __name__ == "__main__":
    unittest.main()
