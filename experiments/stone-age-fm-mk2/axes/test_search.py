import tempfile
import unittest
from pathlib import Path

import numpy as np

from candidates import search as s
from . import params as pm
from . import search as ax
from . import stereo


def fake_eval(points):
    """Scores that trade off: notes wants coarse0 high, timbre wants it low; space wants rt60, level gain 0."""
    return [dict(key=pm.key(p), params=p, details={},
                 scores=dict(notes=1 - p["coarse0"] / 8, timbre=p["coarse0"] / 8 + abs(p["detune"] - 3) / 7,
                             space=abs(p["rt60"] - 2) / 4, level=abs(p["gain_db"]) / 12)) for p in points]


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        self.t += 40.0  # each call advances 40 s
        return self.t


class SearchTest(unittest.TestCase):
    def test_run_caches_stops_on_the_cap_and_resumes(self):
        with tempfile.TemporaryDirectory() as d:
            out, lines = Path(d), []
            ax.run(fake_eval, out, "t", [pm.with_extras(s.base_params())], 2, 1, max_min=10, plateau_min=60,
                   clock=Clock(), stamp=lambda: "T", say=lines.append)
            n = len((out / "t.jsonl").read_text().splitlines())
            self.assertGreater(n, 100)
            self.assertIn("wall cap", lines[-1])
            lines2 = []
            ax.run(fake_eval, out, "t", [], 2, 1, max_min=1, plateau_min=60, clock=Clock(), stamp=lambda: "T", say=lines2.append)
            self.assertIn("cached %d" % n, lines2[0])
            keys = [__import__("json").loads(x)["key"] for x in (out / "t.jsonl").read_text().splitlines()]
            self.assertEqual(len(keys), len(set(keys)))  # nothing evaluated twice

    def test_front_has_tradeoffs_and_axis_bests_improve(self):
        with tempfile.TemporaryDirectory() as d:
            cache = ax.run(fake_eval, Path(d), "t", [], 2, 3, max_min=8, plateau_min=60, clock=Clock(), say=lambda _: None)
            rows = list(cache.values())
            self.assertLess(min(r["scores"]["space"] for r in rows), 0.05)
            self.assertLess(min(r["scores"]["level"] for r in rows), 0.05)

    def test_plateau_stops_a_search_that_stops_improving(self):
        with tempfile.TemporaryDirectory() as d:
            flat = lambda pts: [dict(key=pm.key(p), params=p, details={}, scores=dict(notes=1.0, timbre=1.0, space=1.0, level=1.0)) for p in pts]
            lines = []
            ax.run(flat, Path(d), "t", [], 2, 1, max_min=600, plateau_min=5, clock=Clock(), say=lines.append)
            self.assertIn("plateau", lines[-1])

    def test_vced_seeds_read_voices(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.vced").write_bytes(bytes(155))
            (Path(d) / "short.vced").write_bytes(bytes(10))
            seeds = ax.vced_seeds(d, Path(d) / "missing")
            self.assertEqual(len(seeds), 1)
            self.assertEqual(seeds[0], pm.clip(seeds[0]))


class ParamsAndStereoTest(unittest.TestCase):
    def test_mutate_and_random_stay_in_range(self):
        rng = np.random.default_rng(0)
        for p in [pm.random_point(rng)] + [pm.mutate(pm.with_extras(s.base_params()), rng, 0.3) for _ in range(20)]:
            self.assertEqual(p, pm.clip(p))
            self.assertTrue(-1 <= p["pan"] <= 1 and 0 <= p["width"] <= 1)

    def test_width_zero_gives_identical_tails_and_one_decorrelates(self):
        dry = np.random.default_rng(0).standard_normal(22050)
        same = stereo.stereo_space(dry, 1.0, 1.0, 0.0, 0.0)
        wide = stereo.stereo_space(dry, 1.0, 1.0, 1.0, 0.0)
        self.assertGreater(np.corrcoef(same[0], same[1])[0, 1], 0.999)
        self.assertLess(np.corrcoef(wide[0], wide[1])[0, 1], 0.9)

    def test_pan_is_constant_power(self):
        for pan in (-1, -0.3, 0, 0.7, 1):
            gl, gr = stereo.pan_gains(pan)
            self.assertAlmostEqual(gl ** 2 + gr ** 2, 2.0)
        self.assertAlmostEqual(stereo.pan_gains(-1)[1], 0.0)


if __name__ == "__main__":
    unittest.main()


class DryfitSeedsTest(unittest.TestCase):
    def test_best_train_voices_become_seeds_with_space_defaults(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "dryfit.jsonl"
            rows = [dict(key=str(i), params={"lvl0": 10 + i}, train=float(5 - i), valid=1.0) for i in range(4)]
            rows.append(dict(key="nan", params={"lvl0": 99}, train=float("nan"), valid=1.0))
            f.write_text("\n".join(json.dumps(r) for r in rows))
            seeds = ax.dryfit_seeds(f, n=2)
            self.assertEqual([x["lvl0"] for x in seeds], [13, 12])
            self.assertEqual(seeds[0]["rt60"], 2.5)
            self.assertEqual(ax.dryfit_seeds(Path(d) / "missing.jsonl"), [])


class Stage2Test(unittest.TestCase):
    def test_only_space_keys_move_and_the_voice_is_kept(self):
        from . import stage2
        voice = {k: v for k, v in pm.with_extras(s.base_params()).items() if k not in pm.EXTRA}
        rng = np.random.default_rng(0)
        rows = stage2.run(fake_eval, voice, 90, rng)
        self.assertGreater(len(rows), 90)
        for r in rows:
            self.assertEqual({k: r["params"][k] for k in voice}, voice)
        self.assertGreater(len({r["params"]["rt60"] for r in rows}), 50)
