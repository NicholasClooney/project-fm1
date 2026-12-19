import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from tools.marinas import blindab

SR = 22050


def tone(f, amp):
    t = np.arange(SR) / SR
    return amp * np.sin(2 * np.pi * f * t)


class BlindTests(unittest.TestCase):
    def test_build_and_unblind(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "page"
            trials = [{"name": "clipA", "candidates": {"F": tone(440, 0.1), "G": tone(550, 0.5)},
                       "reference": tone(440, 0.3)},
                      {"name": "clipB", "candidates": {"F": tone(300, 0.2), "G": tone(310, 0.2), "H": tone(320, 0.2)}}]
            key = blindab.build_set(out, trials, sr=SR, seed=3)
            html = (out / "index.html").read_text()
            self.assertNotIn("clipA", html)
            self.assertNotIn('"G"', html)
            self.assertTrue((out / "index.md").exists())
            self.assertEqual(len(list((out / "audio").glob("*.wav"))), 2 + 1 + 3)
            kp = Path(d) / "page-key.json"
            self.assertTrue(kp.exists())
            self.assertFalse((out / "page-key.json").exists())
            self.assertEqual(json.loads(kp.read_text()), key)
            self.assertEqual(sorted(key["trials"][1]["labels"].values()), ["F", "G", "H"])
            # deterministic by seed, different with another seed in some case
            key2 = blindab.build_set(Path(d) / "p2", trials, sr=SR, seed=3)
            self.assertEqual(key2["trials"], key["trials"])
            lab = key["trials"][0]["labels"]
            ans = {"t1": "A", "t2": "tie"}
            self.assertEqual(blindab.unblind(key, ans), {"clipA": lab["A"], "clipB": "tie"})

    def test_levels_are_matched(self):
        from tools.marinas import score as S
        from scipy.io import wavfile
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "p"
            blindab.build_set(out, [{"name": "x", "candidates": {"q": tone(440, 0.05), "r": tone(440, 0.4)}}], sr=SR)
            ls = []
            for f in sorted((out / "audio").glob("*.wav")):
                _, w = wavfile.read(f)
                ls.append(S.loudness_db(w / 32767.0, SR))
            self.assertLess(max(ls) - min(ls), 0.2)


if __name__ == "__main__":
    unittest.main()
