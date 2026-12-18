import random
import unittest

import engine
import stoneage


class SceneTests(unittest.TestCase):
    def test_playback(self):
        for name, (minimum, maximum) in {
            "town": (4, 6), "field": (3, 5), "battle": (5, 6), "dungeon": (2, 3)
        }.items():
            with self.subTest(scene=name):
                active = set()
                last = -engine.GAP
                attacks = 0
                events = stoneage.score(120000, random.Random(11), name)
                self.assertEqual(events[0][1][0], 0xC0)
                for t, message in events:
                    last = max(t, last + engine.GAP)
                    if message[0] == 0x90:
                        self.assertLessEqual(last - t, engine.GAP)
                        self.assertNotIn(message[1], active)
                        active.add(message[1])
                        self.assertLessEqual(len(active), 3)
                        attacks += 1
                    elif message[0] == 0x80:
                        active.remove(message[1])
                self.assertFalse(active)
                self.assertTrue(minimum <= attacks / 120 <= maximum)
