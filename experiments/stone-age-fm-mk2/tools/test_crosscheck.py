"""Tests for tools/crosscheck.py and tools/transcribe_all.py. Run: uv run python -m unittest discover -s tools -p "test_*.py"."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crosscheck as cc  # noqa: E402
import transcribe_all as ta  # noqa: E402


def n(t, midi, d=0.2, v=100):
    return dict(start_s=t, dur_s=d, midi=midi, vel=v)


class Matching(unittest.TestCase):
    def test_perfect_and_pitch_class(self):
        ref = [n(0, 60), n(1, 64)]
        est = [n(0.01, 72), n(1.02, 64)]  # first is an octave up
        s = cc.score(est, ref, 0.05)
        self.assertEqual(s["onset"][:2], (1.0, 1.0))
        self.assertEqual(s["pitch_class"][:2], (1.0, 1.0))
        self.assertEqual(s["exact"][:2], (0.5, 0.5))

    def test_one_to_one_and_tolerance(self):
        ref = [n(0, 60)]
        self.assertEqual(cc.match_count([n(0.01, 60), n(0.02, 60)], ref, 0.05), 1)
        self.assertEqual(cc.match_count([n(0.2, 60)], ref, 0.05), 0)

    def test_best_offset(self):
        ref = [n(t, 60) for t in (0.0, 0.5, 1.0, 1.5)]
        est = [n(t + 0.07, 60) for t in (0.0, 0.5, 1.0, 1.5)]
        self.assertAlmostEqual(cc.best_offset(est, ref, tol=0.02), -0.07, places=2)

    def test_in_window_rebases(self):
        self.assertEqual(cc.in_window([n(5, 60), n(9, 60)], 4, 8)[0]["start_s"], 1)
        self.assertEqual(len(cc.in_window([n(5, 60), n(9, 60)], 4, 8)), 1)


class Drums(unittest.TestCase):
    def test_clicks_found(self):
        sr = 22050
        x = np.zeros(sr * 2)
        rng = np.random.default_rng(0)
        for t in (0.5, 1.0, 1.5):
            i = int(t * sr)
            x[i:i + 400] = rng.standard_normal(400) * np.exp(-np.arange(400) / 60)
        got = cc.drum_onsets(x, sr)
        self.assertEqual(len(got), 3)
        for g, t in zip(got, (0.5, 1.0, 1.5)):
            self.assertLess(abs(g - t), 0.04)


class Chroma(unittest.TestCase):
    def test_slide_finds_placement_and_transposition(self):
        pat = [n(0, 60, 0.5), n(1, 64, 0.5), n(2, 67, 0.5)]
        tmpl = cc.chroma(pat, 3)
        tgt = cc.chroma([dict(x, start_s=x["start_s"] + 10) for x in pat], 20)
        _, b0, ba = cc.slide(tmpl, tgt)
        self.assertAlmostEqual(b0[0], 1.0, places=5)
        self.assertEqual(b0[1], 40)
        up = cc.chroma([dict(x, midi=x["midi"] + 2, start_s=x["start_s"] + 4) for x in pat], 20)
        self.assertLess(cc.slide(tmpl, up)[1][0], 0.9)
        self.assertAlmostEqual(cc.slide(tmpl, up)[2][0], 1.0, places=5)

    def test_split_other(self):
        s = cc.split_other([n(0, 70), n(0, 55)])
        self.assertEqual((len(s["air"]), len(s["dry"])), (1, 1))


class Pipeline(unittest.TestCase):
    def test_run_all_resumes_and_indexes(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            ta.INDEX = d / "index.json"
            ta.WAV_DIR = d / "wav"
            calls, clock = [], iter(range(0, 100, 5))
            def process(wav):
                calls.append(wav.name)
                return d / ("h_" + wav.stem)
            decoder = lambda ogg, wav: wav
            oggs = [Path("a.ogg"), Path("b.ogg")]
            ta.run_all(oggs[:1], process, decoder, clock=lambda: next(clock))
            idx = ta.run_all(oggs, process, decoder, clock=lambda: next(clock))
            self.assertEqual(idx, {"a": "h_a", "b": "h_b"})
            self.assertEqual(calls, ["a.wav", "a.wav", "b.wav"])  # skipping is run_stems' cache, not ours


if __name__ == "__main__":
    unittest.main()
