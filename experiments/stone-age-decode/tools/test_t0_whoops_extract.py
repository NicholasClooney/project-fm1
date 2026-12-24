"""Tests for t0_whoops_extract.py on synthetic sound (no game audio, no afconvert).

    scratch/venv/bin/python -m unittest discover -s tools -p 'test_t0_whoops*.py'
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t0_whoops_extract as W

N = 29 * W.BAR


def stereo(x):
    return np.stack([x, x], 1)


def whoops():
    """A 800 Hz call in the first half of every bar from bar 21."""
    t = np.arange(N) / W.SR
    on = (np.arange(N) >= 20 * W.BAR) & (np.arange(N) < 28 * W.BAR) & ((np.arange(N) % W.BAR) < W.BAR // 2)
    return stereo(0.2 * np.sin(2 * np.pi * 800 * t) * on)


def drums(rng):
    """A noise burst on every beat plus a 60 Hz thud."""
    t = np.arange(N) / W.SR
    hit = (np.arange(N) % (W.BAR // 4)) < 2000
    return stereo(0.2 * rng.standard_normal(N) * hit + 0.2 * np.sin(2 * np.pi * 60 * t))


class Extract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        root = Path(cls.tmp.name)
        rng = np.random.default_rng(1)
        w, d = whoops(), drums(rng)
        t = np.arange(N) / W.SR
        mallet = stereo(0.05 * np.sin(2 * np.pi * 1047 * t) * ((np.arange(N) >= 24 * W.BAR) & (np.arange(N) < 26 * W.BAR)))
        cls.original = root / "original.wav"
        sf.write(cls.original, w + d + mallet, W.SR)
        stems, v3 = root / "stems", root / "v3"
        stems.mkdir()
        v3.mkdir()
        sf.write(stems / "vocals.wav", w + 0.1 * d, W.SR)   # a stem that leaks a tenth of the drums
        sf.write(stems / "drums.wav", d, W.SR)
        sf.write(v3 / "t0_v3_full_mix.wav", d + mallet, W.SR)
        sf.write(v3 / "t0_v3_drum_layer_alone.wav", d, W.SR)
        sf.write(v3 / "t0_v3_mallet_alone.wav", mallet, W.SR)
        cls.out = root / "out"
        cls.converted = []
        cls.results, cls.best = W.main(cls.original, stems, v3, cls.out,
                                       convert=lambda wav, m4a: cls.converted.append(m4a.name))

    def test_user_gets_every_listening_file_as_wav_and_m4a(self):
        wavs = sorted(p.stem for p in self.out.glob("*.wav"))
        self.assertEqual(len(wavs), 6)
        self.assertEqual(sorted(n[:-4] for n in self.converted), wavs)
        self.assertTrue(any(n.startswith("v3_bars21-28_with_whoops_") for n in wavs))

    def test_whoops_alone_keep_the_original_sample_rate(self):
        for name, _key, _text in W.METHODS:
            self.assertEqual(sf.info(self.out / f"{name}_whoops_alone.wav").samplerate, 22050)

    def test_leaky_stem_reads_about_twenty_db_below_the_original(self):
        a = self.results["a"]
        self.assertAlmostEqual(a["deep_drum_db"], -20.0, delta=1.0)
        self.assertAlmostEqual(a["shaker_hand_3_11k_db"], -20.0, delta=1.5)
        self.assertEqual(self.results["original"]["deep_drum_db"], 0.0)

    def test_band_limit_and_model_each_lower_the_leak(self):
        r = self.results
        self.assertLess(r["b"]["deep_drum_db"], r["a"]["deep_drum_db"] - 20)
        self.assertLess(r["c"]["shaker_hand_3_11k_db"], r["a"]["shaker_hand_3_11k_db"] - 6)
        self.assertLess(r["c"]["leak_db"], r["a"]["leak_db"])
        self.assertGreater(r["c"]["whoops_kept_db"], -3.0)

    def test_index_names_the_cleanest_method(self):
        saved = json.loads((self.out / "leak.json").read_text())
        self.assertEqual(saved["best"], self.best)
        self.assertIn(f"| {self.best} (cleanest) |", (self.out / "index.md").read_text())

    def test_gate_closes_between_calls(self):
        key = np.zeros(W.SR)
        key[10000:20000] = np.sin(np.arange(10000) * 0.1)
        g = W.gate_gain(key)
        self.assertGreater(g[12000:19000].min(), 0.99)
        self.assertEqual(g[:5000].max(), 0.0)
        self.assertEqual(g[30000:].max(), 0.0)


if __name__ == "__main__":
    unittest.main()
