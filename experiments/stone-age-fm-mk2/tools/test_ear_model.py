import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

import ear_model as em

rng = np.random.default_rng(0)
T = np.arange(em.SR * 2) / em.SR


def tone(freqs, noise=0.0):
    x = sum(np.sin(2 * np.pi * f * T) for f in freqs) * np.exp(-3 * (T % 0.5))
    return x / 4 + noise * rng.standard_normal(len(T))


def write(path, x):
    wavfile.write(str(path), em.SR, (np.clip(x, -1, 1) * 32000).astype(np.int16))


class EarModelTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.orig = tone([220, 330, 1760])
        write(self.d / "original.wav", self.orig)

    def tearDown(self):
        self.tmp.cleanup()

    def test_identical_beats_wrong_notes_and_noise(self):
        f_same = em.features(self.orig, self.orig)
        f_bad = em.features(tone([233, 349, 3000], noise=0.05), self.orig)
        self.assertAlmostEqual(f_same["mrstft_sc"], 0, places=6)
        self.assertGreater(f_bad["mrstft_sc"], f_same["mrstft_sc"])
        self.assertGreater(f_same["note_match"], f_bad["note_match"])

    def test_fit_rank_and_cache(self):
        ids = {}
        for i in range(8):
            x = tone([220, 330, 1760], noise=0.02 * i) if i < 4 else tone([233 + 7 * i, 349, 3000], noise=0.02 * i)
            write(self.d / f"c{i}.wav", x)
            ids[f"c{i}"] = {"rating": 5 - i // 2}
        (self.d / "results.json").write_text(json.dumps({"by_id": ids}))
        cp, mp = self.d / "cache.json", self.d / "model.json"
        model, names, y, pred = em.fit([f"{self.d / 'results.json'}:{self.d}"], out=mp, cache_path=cp, log=lambda *_: None)
        self.assertEqual(len(names), 8)
        self.assertTrue(mp.exists() and cp.exists())
        ranked = em.rank(self.d, self.d / "original.wav", model, cp)
        self.assertEqual(len(ranked), 8)
        self.assertEqual(ranked[0][1][:2], "c0")
        self.assertTrue(ranked[0][0] > ranked[-1][0])
        self.assertGreater(em.score(self.d / "c0.wav", self.d / "original.wav", model), em.score(self.d / "c7.wav", self.d / "original.wav", model))

    def test_unrated_skipped(self):
        write(self.d / "c0.wav", self.orig)
        (self.d / "results.json").write_text(json.dumps({"by_id": {"c0": {"rating": None}, "zz": {"rating": 3}}}))
        names, X, y = em.collect([f"{self.d / 'results.json'}:{self.d}"], {})
        self.assertEqual(len(y), 0)


if __name__ == "__main__":
    unittest.main()
