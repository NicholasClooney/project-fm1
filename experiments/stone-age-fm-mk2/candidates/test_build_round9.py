import unittest

import numpy as np

from . import build_round9 as r9


class SelectTest(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(0)
        self.a, self.b = rng.standard_normal(2000), rng.standard_normal(2000)
        self.clips = {"dup_of_control": self.a + 0.01 * rng.standard_normal(2000), "far": self.b,
                      "dup_of_far": self.b + 0.01 * rng.standard_normal(2000), "low": rng.standard_normal(2000)}

    def rows(self, ears):
        return [dict(k=k, ear=e) for k, e in ears]

    def test_filters_corr_and_ear(self):
        rows = self.rows([("dup_of_control", 2.5), ("far", 2.4), ("dup_of_far", 2.3), ("low", 1.0)])
        out = r9.select(rows, lambda r: self.clips[r["k"]], self.a, 1.9)
        self.assertEqual([r["k"] for r in out], ["far"])

    def test_nothing_above_control(self):
        rows = self.rows([("far", 1.8)])
        self.assertEqual(r9.select(rows, lambda r: self.clips[r["k"]], self.a, 1.9), [])


if __name__ == "__main__":
    unittest.main()
