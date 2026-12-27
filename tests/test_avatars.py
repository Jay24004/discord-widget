"""Run with: python -m unittest discover -s tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from routes.room import _avatar_url


class AvatarTests(unittest.TestCase):
    def test_stable_per_person_and_room(self):
        self.assertEqual(_avatar_url("r1", "guest:1"), _avatar_url("r1", "guest:1"))
        self.assertNotEqual(_avatar_url("r1", "guest:1"), _avatar_url("r1", "guest:2"))
        self.assertNotEqual(_avatar_url("r1", "guest:1"), _avatar_url("r2", "guest:1"))

    def test_id_is_not_sent_to_the_avatar_service(self):
        self.assertNotIn("1234", _avatar_url("r1", "guest:1234"))


if __name__ == "__main__":
    unittest.main()
