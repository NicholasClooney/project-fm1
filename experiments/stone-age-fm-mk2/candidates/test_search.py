"""Light tests for candidates.search (no audio inputs needed)."""
import unittest

import numpy as np

from . import build as b
from . import search as s


class SearchTest(unittest.TestCase):
    def test_base_params_make_a_155_byte_voice(self):
        v = s.make_voice(s.base_params())
        self.assertEqual(len(v), 155)
        self.assertEqual(v[135], 0)

    def test_clip_and_key_are_stable(self):
        p = s.clip({**s.base_params(), "lvl0": 500, "air_dur": -3})
        self.assertEqual((p["lvl0"], p["air_dur"]), (99, 0.3))
        self.assertEqual(s.key(p), s.key(dict(reversed(list(p.items())))))

    def test_identical_audio_scores_zero_distance(self):
        x = np.random.default_rng(0).standard_normal(b.N)
        r = s.Scorer(x).score(x)
        self.assertLess(r["loss"], 1e-6)

    def test_mutate_stays_in_range(self):
        rng = np.random.default_rng(1)
        p = s.mutate(s.base_params(), rng, 0.5)
        self.assertEqual(p, s.clip(p))


if __name__ == "__main__":
    unittest.main()
