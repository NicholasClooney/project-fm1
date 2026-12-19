"""Offline checks for the round-4 builder: injected synthetic renders, no real audio."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from tools.m24 import blind_round as br

RATE = 22050


def tone(amp, seconds=1.0):
    t = np.arange(int(RATE * seconds)) / RATE
    return (amp * np.sin(2 * np.pi * 440 * t) * 32767).astype(np.int16)


class BlindRoundTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.renders = self.dir / "renders"
        self.renders.mkdir()
        self.names = ["a", "b", "c"]
        for n in ["original", *self.names]:
            wavfile.write(self.renders / f"{n}.wav", RATE, tone(0.3))

    def build(self, seed=1):
        return br.build(self.renders, self.dir / "out", self.dir / "priv", seed, self.names, [1.0, 2.0])

    def test_served_dir_is_opaque_and_mapping_is_private(self):
        m = self.build()
        served = sorted(p.name for p in (self.dir / "out").iterdir())
        self.assertEqual(served, ["manifest.json", "ref.wav", "s1.wav", "s2.wav", "s3.wav"])
        self.assertNotIn("original", json.dumps(m))
        mapping = json.loads((self.dir / "priv/mapping.json").read_text())["mapping"]
        self.assertEqual(sorted(mapping.values()), self.names)

    def test_shuffle_is_seeded(self):
        self.build(seed=1)
        a = (self.dir / "priv/mapping.json").read_text()
        self.build(seed=1)
        self.assertEqual(a, (self.dir / "priv/mapping.json").read_text())

    def test_loudness_mismatch_is_rejected(self):
        wavfile.write(self.renders / "b.wav", RATE, tone(0.15))
        with self.assertRaises(ValueError):
            self.build()

    def test_loops_cover_the_hits_and_stay_inside_the_clip(self):
        ls = br.loops()
        self.assertEqual(len(ls), 7)
        self.assertTrue(all(0 <= l["start"] < l["end"] <= 9.7 for l in ls))


if __name__ == "__main__":
    unittest.main()
