import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

try:
    import soundfile as sf
except ImportError:  # only the embed venv has it: skip the module under the default `uv run python -m unittest`
    raise unittest.SkipTest("needs the embed venv (soundfile); see docs/technical/toolchain.md")

from embed import metrics
from embed.benchmark import evaluate, leave_round_out
from embed.items import Item, load_items


def tone(freq, seconds=1.0, sr=metrics.SR, amp=0.3):
    t = np.arange(int(seconds * sr)) / sr
    return amp * np.sin(2 * np.pi * freq * t)


class MetricsTest(unittest.TestCase):
    def test_identical_is_zero_and_different_pitch_is_farther(self):
        a, b = tone(440), tone(660)
        for name, fn in metrics.SIGNAL_METRICS.items():
            with self.subTest(name):
                self.assertAlmostEqual(fn(a, a), 0, places=4)
                self.assertGreater(fn(b, a), fn(tone(442), a))

    def test_cosine_and_frame_distances(self):
        v = np.array([1.0, 0, 0])
        self.assertAlmostEqual(metrics.cosine_distance(v, v), 0)
        self.assertAlmostEqual(metrics.cosine_distance(v, [0, 1, 0]), 1)
        seq = np.eye(3)
        self.assertAlmostEqual(metrics.frame_cosine_distance(seq, seq), 0)
        self.assertAlmostEqual(metrics.frame_cosine_distance(seq, seq[::-1][:2]), 1 - 1 / 2)


class EvaluateTest(unittest.TestCase):
    def items(self):
        return [Item(r, f"c{i}", float(i % 5 + 1), Path("x"), Path("o")) for r in (0, 1) for i in range(10)]

    def test_perfect_metric_has_rho_minus_one(self):
        items = self.items()
        rows = evaluate(items, {"m": [-it.rating for it in items], "flip": [it.rating for it in items]}, n_boot=50)
        self.assertAlmostEqual(rows["m"]["pooled"], -1.0)
        self.assertAlmostEqual(rows["flip"]["pooled"], 1.0)
        self.assertAlmostEqual(rows["flip"]["mean_round"], 1.0)

    def test_leave_round_out_picks_on_other_rounds(self):
        items = self.items()
        good = [-it.rating for it in items]
        noise = list(np.random.default_rng(0).random(len(items)))
        res = leave_round_out(items, {"noise": noise, "good": good}, ["noise", "good"])
        self.assertEqual({n for n, _ in res.values()}, {"good"})


class ItemsTest(unittest.TestCase):
    def test_skips_unrated_and_missing_audio(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for name in ("a", "b", "original"):
                sf.write(d / f"{name}.wav", tone(440, 0.1), metrics.SR)
            (d / "res.json").write_text(json.dumps({"by_id": {"a": {"rating": 3}, "b": {"rating": None}, "gone": {"rating": 2}}}))
            (d / "rounds.json").write_text(json.dumps([{"round": 7, "results": str(d / "res.json"), "audio": str(d)}]))
            items = load_items(d / "rounds.json")
        self.assertEqual([(i.round, i.id, i.rating) for i in items], [(7, "a", 3.0)])


if __name__ == "__main__":
    unittest.main()
