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


class TrackTests(unittest.TestCase):
    def profiles(self):
        import json
        from pathlib import Path
        return json.loads(Path("profiles/stoneage.json").read_text())

    def test_profile_keeps_counts_not_sequences(self):
        # Only unordered counts are stored, so no reference sequence can be copied.
        for name in ("town", "battle"):
            notes = self.profiles()[name]["track"]["notes"]
            self.assertIsInstance(notes["lead_interval_counts_semitones"], dict)
            self.assertNotIn("sequence", " ".join(notes))

    def test_seeds_differ_and_stay_close_to_reference(self):
        from tools import compare_stoneage
        for name, limit in (("town", 0.1), ("battle", 0.2)):
            with self.subTest(scene=name):
                a = list(stoneage.phrase(name, self.profiles()[name], random.Random(1)))
                b = list(stoneage.phrase(name, self.profiles()[name], random.Random(2)))
                self.assertNotEqual(a, b)
                interval, rhythm = compare_stoneage.compare(name, self.profiles()[name])
                self.assertLess(interval, limit)
                self.assertLess(rhythm, 0.01)
