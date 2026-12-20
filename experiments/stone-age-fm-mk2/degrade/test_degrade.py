import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from . import dataset, features, heads, ops, spec as sp
from .ops import SR

NOTES = [{"start_s": 0.1 + 0.3 * i, "dur_s": 0.25, "midi": 60 + i, "vel": 80} for i in range(8)]


def tune(seconds=2.6, seed=0):
    """A few decaying notes with a little noise, so every feature has something to measure."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * SR)) / SR
    x = np.zeros_like(t)
    for n in NOTES:
        f = 440 * 2 ** ((n["midi"] - 69) / 12)
        m = t >= n["start_s"]
        tt = t[m] - n["start_s"]
        x[m] += np.exp(-tt * 6) * (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * 3 * f * tt))
    return 0.3 * x / np.abs(x).max() + 0.002 * rng.standard_normal(len(x))


def stereo(seed=0):
    """Left is the tune, right a quieter copy a few samples later plus its own noise: real side content."""
    left = tune(seed=seed)
    right = 0.7 * np.roll(left, 20) + 0.002 * np.random.default_rng(seed + 50).standard_normal(len(left))
    return np.stack([left, right], axis=1)


def band_db(x, lo, hi):
    X = np.abs(np.fft.rfft(x)) ** 2
    fr = np.fft.rfftfreq(len(x), 1 / SR)
    return 10 * np.log10(X[(fr >= lo) & (fr < hi)].sum() + 1e-12)


class OpsTest(unittest.TestCase):
    def setUp(self):
        self.x = tune()
        self.rng = np.random.default_rng(1)

    def test_same_length_and_finite(self):
        for y in (ops.wrong_notes(self.x, self.rng, 4, NOTES), ops.wrong_notes(self.x, self.rng, 3, NOTES, "swap"),
                  ops.muddy(self.x, self.rng, 9), ops.harsh(self.x, self.rng, 9), ops.harsh(self.x, self.rng, 9, "excite"),
                  ops.thin(self.x, self.rng, 250), ops.thin(self.x, self.rng, 250, "narrow"), ops.dry(self.x, self.rng, 50),
                  ops.level_offset(self.x, self.rng, 6), ops.timing(self.x, self.rng, 30, NOTES)):
            self.assertEqual(len(y), len(self.x))
            self.assertTrue(np.isfinite(y).all())

    def test_muddy_raises_low_mid_only(self):
        y = ops.muddy(self.x, self.rng, 12)
        self.assertGreater(band_db(y, 200, 350) - band_db(self.x, 200, 350), 3)
        self.assertLess(abs(band_db(y, 5000, 9000) - band_db(self.x, 5000, 9000)), 1)

    def test_harsh_eq_raises_presence_band(self):
        y = ops.harsh(self.x, self.rng, 12)
        self.assertGreater(band_db(y, 2500, 4000) - band_db(self.x, 2500, 4000), 3)

    def test_thin_removes_lows(self):
        y = ops.thin(self.x, self.rng, 600)
        self.assertLess(band_db(y, 50, 300) - band_db(self.x, 50, 300), -10)

    def test_level_is_exact_gain(self):
        y = ops.level_offset(self.x, self.rng, 6)
        self.assertAlmostEqual(abs(20 * np.log10(np.std(y) / np.std(self.x))), 6, places=3)

    def test_dry_shortens_decay_not_attack(self):
        y = ops.dry(self.x, self.rng, 25)
        a, b = int(0.1 * SR), int(0.1 * SR) + 200
        self.assertAlmostEqual(np.abs(y[a:b]).max() / np.abs(self.x[a:b]).max(), 1.0, delta=0.2)
        tail = slice(int(0.28 * SR), int(0.38 * SR))
        self.assertLess(np.abs(y[tail]).mean(), 0.6 * np.abs(self.x[tail]).mean())

    def test_wrong_notes_changes_only_near_chosen_notes(self):
        y = ops.wrong_notes(self.x, self.rng, 1, NOTES)
        diff = np.abs(y - self.x) > 1e-9
        self.assertTrue(diff.any())
        self.assertLess(diff.mean(), 0.2)

    def test_swap_conserves_the_samples_multiset_roughly(self):
        y = ops.wrong_notes(self.x, self.rng, 2, NOTES, "swap")
        self.assertAlmostEqual(np.sum(y ** 2) / np.sum(self.x ** 2), 1.0, delta=0.25)

    def test_timing_zero_is_identity_and_more_moves(self):
        self.assertTrue(np.allclose(ops.timing(self.x, np.random.default_rng(3), 0, NOTES), self.x))
        self.assertFalse(np.allclose(ops.timing(self.x, np.random.default_rng(3), 40, NOTES), self.x))

    def test_ops_deterministic_given_generator(self):
        a = ops.wrong_notes(self.x, np.random.default_rng(5), 4, NOTES)
        b = ops.wrong_notes(self.x, np.random.default_rng(5), 4, NOTES)
        self.assertTrue(np.array_equal(a, b))

    def test_width_zero_is_mono_and_one_is_identity(self):
        st = stereo()
        w0 = ops.width(st, self.rng, 0.0)
        self.assertTrue(np.allclose(w0[:, 0], w0[:, 1]))
        self.assertTrue(np.allclose(ops.width(st, self.rng, 1.0), st))
        self.assertTrue(np.allclose(w0.mean(axis=1), st.mean(axis=1)))

    def test_pan_moves_balance_by_level_db(self):
        st = stereo()
        y = ops.pan(st, np.random.default_rng(2), 6)
        bal = lambda a: 10 * np.log10(np.sum(a[:, 0] ** 2) / np.sum(a[:, 1] ** 2))
        self.assertAlmostEqual(abs(bal(y) - bal(st)), 6, places=3)

    def test_too_few_notes_is_identity(self):
        self.assertTrue(np.array_equal(ops.wrong_notes(self.x, self.rng, 4, NOTES[:1]), self.x))


class SpecTest(unittest.TestCase):
    def test_grid_size_and_unique_ids(self):
        g = sp.grid(["a", "b"], range(3))
        self.assertEqual(len(g), 2 + 2 * 3 * 72)
        self.assertEqual(len({s.id for s in g}), len(g))

    def test_severity_runs_one_sixth_to_one(self):
        s = [x for x in sp.grid(["a"], [0]) if x.axis == "muddy"]
        self.assertEqual([round(x.severity * 6) for x in s], [1, 2, 3, 4, 5, 6])
        self.assertEqual(sp.Spec("a", "clean", "", 0, 0).severity, 0.0)

    def test_render_is_deterministic_and_equal_rms_except_level(self):
        x = stereo()
        s = sp.Spec("a", "harsh", "eq", 4, 7)
        y1, y2 = sp.render(s, x, NOTES), sp.render(s, x, NOTES)
        self.assertTrue(np.array_equal(y1, y2))
        self.assertEqual(y1.shape, x.shape)
        self.assertAlmostEqual(np.sqrt(np.mean(y1 ** 2)), np.sqrt(np.mean(x ** 2)), places=4)
        lv = sp.render(sp.Spec("a", "level", "gain", 5, 0), x, NOTES)
        self.assertGreater(abs(np.sqrt(np.mean(lv ** 2)) / np.sqrt(np.mean(x ** 2)) - 1), 0.5)

    def test_seed_changes_random_choices(self):
        x = stereo()
        a = sp.render(sp.Spec("a", "wrong_notes", "shift", 2, 0), x, NOTES)
        b = sp.render(sp.Spec("a", "wrong_notes", "shift", 2, 1), x, NOTES)
        self.assertFalse(np.array_equal(a, b))

    def test_clean_is_the_source(self):
        x = stereo()
        self.assertTrue(np.array_equal(sp.render(sp.Spec("a", "clean", "", 0, 0), x, NOTES), x))


class FeatureTest(unittest.TestCase):
    def setUp(self):
        self.x = stereo()
        self.ref = features.Reference(self.x)

    def test_clean_is_zero_distance(self):
        f = features.compute(self.ref, self.x)
        for k in ("mrstft_sc", "level_db", "tail_db", "lag_abs_ms", "frame_lsd_max"):
            self.assertAlmostEqual(f[k], 0.0, places=6)
        self.assertAlmostEqual(f["chroma_mean"], 1.0, places=4)

    def test_each_axis_moves_its_feature(self):
        f = lambda axis, v, li: features.compute(self.ref, sp.render(sp.Spec("a", axis, v, li, 0), self.x, NOTES))
        m, h = f("muddy", "eq", 5), f("harsh", "eq", 5)
        w, p = f("width", "side", 5), f("pan", "balance", 5)
        self.assertLess(w["side_db"], -10)
        self.assertGreater(abs(p["balance_db"]), 10)
        self.assertGreater(m["band_200_350"] - m["band_1800_3000"], 3)
        self.assertGreater(h["band_3000_5000"] - h["band_200_350"], 3)
        self.assertGreater(f("timing", "jitter", 5)["lag_std_ms"], f("timing", "jitter", 0)["lag_std_ms"])
        self.assertAlmostEqual(abs(f("level", "gain", 2)["level_db"]), 6, places=1)
        self.assertLess(f("dry", "tail", 5)["tail_db"], -0.5)
        self.assertLess(f("wrong_notes", "shift", 5)["chroma_p10"], 0.99)


class MonoSourceTest(unittest.TestCase):
    def test_width_skipped_for_mono_source(self):
        g = sp.grid(["a", "m"], [0], mono=["m"])
        self.assertEqual(sum(1 for x in g if x.axis == "width"), 6)
        self.assertTrue(dataset.is_mono(np.repeat(tune()[:, None], 2, axis=1)))
        self.assertFalse(dataset.is_mono(stereo()))


class SerialPool:
    """Stands in for multiprocessing.Pool: same calls, runs in this process."""

    def __init__(self, n, initializer, initargs):
        initializer(*initargs)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def imap_unordered(self, fn, items, chunksize=1):
        return map(fn, items)


class DatasetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for name, seed in (("a", 0), ("b", 1)):
            dataset.write_wav(self.tmp / f"{name}.wav", stereo(seed))
        self.sources = {"a": self.tmp / "a.wav", "b": self.tmp / "b.wav"}
        self.out = self.tmp / "out"

    def build(self, seeds):
        return dataset.build(self.sources, NOTES, seeds, self.out, log=lambda *_: None, pool_factory=SerialPool)

    def test_build_resumes_and_extends(self):
        self.assertEqual(self.build(1), 2 + 2 * 72)
        self.assertEqual(self.build(1), 0)
        self.assertEqual(self.build(2), 2 * 72)
        rows = dataset.load_rows(self.out / "features.jsonl")
        self.assertEqual(len(rows), 2 + 2 * 72 * 2)
        self.assertEqual(set(rows[0]["f"]), set(features.NAMES))

    def test_audio_kept_for_low_seeds_only(self):
        self.build(2)
        names = {p.stem for p in (self.out / "audio").glob("*.wav")}
        self.assertIn("a-muddy-eq-L2-s0", names)
        self.assertNotIn("a-muddy-eq-L2-s1", names)

    def test_half_line_from_a_killed_run_is_ignored(self):
        self.build(1)
        path = self.out / "features.jsonl"
        path.write_text(path.read_text() + '{"id": "x", "f"')
        self.assertEqual(self.build(1), 0)
        self.assertEqual(len(dataset.load_rows(path)), 2 + 2 * 72)


class HeadsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = Path(tempfile.mkdtemp())
        for name, seed in (("a", 0), ("b", 1)):
            dataset.write_wav(tmp / f"{name}.wav", stereo(seed))
        dataset.build({"a": tmp / "a.wav", "b": tmp / "b.wav"}, NOTES, 6, tmp / "o", log=lambda *_: None, pool_factory=SerialPool)
        cls.rows = dataset.load_rows(tmp / "o" / "features.jsonl")

    def test_auc_basics(self):
        self.assertEqual(heads.auc(np.array([2.0, 3.0]), np.array([0.0, 1.0])), 1.0)
        self.assertEqual(heads.auc(np.array([1.0]), np.array([1.0])), 0.5)

    def test_heads_find_their_own_axis_on_unseen_seeds(self):
        tr = [r for r in self.rows if r["seed"] < 4]
        te = [r for r in self.rows if r["seed"] >= 4]
        rep = heads.evaluate(heads.train(tr), te)
        for axis in ("muddy", "harsh", "level", "dry", "timing", "width", "pan"):
            self.assertGreater(rep["heads"][axis]["auc_vs_rest"], 0.9, axis)
        self.assertGreater(rep["axis_accuracy"], 0.5)

    def test_save_load_and_score_roundtrip(self):
        h = heads.train(self.rows)
        path = Path(tempfile.mkdtemp()) / "h.json"
        heads.save(h, path)
        h2 = heads.load(path)
        f = self.rows[5]["f"]
        a, b = heads.score(h, f), heads.score(h2, f)
        for k in a:
            self.assertAlmostEqual(a[k], b[k], places=9)

    def test_splits_cover_seed_and_source(self):
        s = heads.splits(self.rows, seed_cut=4)
        self.assertEqual(set(s), {"unseen_seeds", "train_original_test_synthetic", "train_synthetic_test_original"})
        tr, te = s["unseen_seeds"]
        self.assertTrue(all(r["seed"] < 4 for r in tr) and all(r["seed"] >= 4 for r in te))


if __name__ == "__main__":
    unittest.main()
