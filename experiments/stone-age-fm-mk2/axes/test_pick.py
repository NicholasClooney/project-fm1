import unittest

import numpy as np

from . import pick, pareto


def row(k, n, t, s, l):
    return dict(key=k, params={}, details={}, scores=dict(notes=n, timbre=t, space=s, level=l))


class PickTest(unittest.TestCase):
    def test_choose_returns_a_base_on_the_front_and_one_axis_variants(self):
        rows = [row("base", 0.5, 5, 1.0, 1.0), row("lvl", 0.5, 5, 1.0, 5.0), row("tim", 0.5, 8.5, 1.0, 1.0),
                row("spc", 0.5, 5, 2.0, 1.0), row("junk", 0.9, 30, 5, 20)]
        base, picks, fr = pick.choose(rows)
        self.assertEqual(base["key"], "base")
        self.assertEqual(picks["level"]["key"], "lvl")
        self.assertEqual(picks["timbre"]["key"], "tim")
        self.assertEqual(picks["space"]["key"], "spc")
        self.assertIsNone(picks["notes"])
        self.assertNotIn("junk", {r["key"] for r in fr})

    def test_render_all_matches_rms_and_avoids_clipping(self):
        class R:
            anchor = np.ones(100) * 0.1

        import axes.params as pm
        orig = np.ones((2, 100)) * 0.2
        pm_heard = pm.heard
        try:
            pm.heard = lambda r, p, notes: np.ones((2, 100)) * p["g"]
            layers, clips = pick.render_all([("a", dict(g=0.1)), ("b", dict(g=3.0))], R, None, orig)
        finally:
            pm.heard = pm_heard
        self.assertLessEqual(max(np.abs(c).max() for c in clips.values()), 0.98 + 1e-9)
        self.assertAlmostEqual(np.sqrt(np.mean(clips["a"] ** 2)) / np.sqrt(np.mean(clips["b"] ** 2)), 1.0, places=6)


if __name__ == "__main__":
    unittest.main()
