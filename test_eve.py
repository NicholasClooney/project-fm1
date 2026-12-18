"""Offline checks for the four-voice EVE arrangement."""
import random
import unittest

import eve


class EveTests(unittest.TestCase):
    def test_voices(self):
        for seed in range(12):
            events = eve.score(120000, random.Random(seed), [])
            active = set()
            velocities = []
            for t, message in events:
                self.assertLessEqual(t, 120000)
                if message[0] == 0x90:
                    _, pitch, velocity = message
                    self.assertTrue(32 <= pitch <= 60)
                    self.assertNotIn(pitch, active)
                    for other in active:
                        self.assertNotIn((pitch - other) % 12, (1, 6, 11))
                    active.add(pitch)
                    self.assertLessEqual(len(active), 4)
                    velocities.append(velocity)
                elif message[0] == 0x80:
                    active.remove(message[1])
            self.assertFalse(active)
            self.assertAlmostEqual(len(velocities) / 120, 2.15, delta=.15)
            self.assertGreaterEqual(max(velocities) - min(velocities), 15)

    def test_program_before_fx_or_keep_ram(self):
        fx = [(2, 32)]
        events = eve.score(1000, random.Random(1), fx, 17)
        self.assertEqual(events[:2], [(0, (0xC0, 17)), (0, (0xB1, 2, 32))])
        self.assertEqual(events[1:], eve.score(1000, random.Random(1), fx, None))
