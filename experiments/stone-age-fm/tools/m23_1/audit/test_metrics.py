"""Behaviour tests for the audit descriptors (no lab export needed).

    ../../scratch/marinas-lab/venv/bin/python -m unittest tools.m23_1.audit.test_metrics
"""
import unittest

import numpy as np

from . import metrics as M

SR = 44100


def sine(db, f=1000, s=3):
    t = np.arange(SR * s) / SR
    return 10 ** (db / 20) * np.sin(2 * np.pi * f * t)


class DescriptorTests(unittest.TestCase):
    def test_lufs_tracks_gain_one_for_one(self):
        self.assertAlmostEqual(M.lufs(sine(-6)) - M.lufs(sine(-12)), 6.0, delta=0.05)

    def test_full_scale_1khz_sine_is_about_minus_3_lufs(self):
        self.assertAlmostEqual(M.lufs(sine(0)), -3.0, delta=0.2)

    def test_crest_of_sine_is_3_db(self):
        self.assertAlmostEqual(M.clip_stats(sine(-10))["crest_db"], 3.0, delta=0.1)

    def test_band_db_puts_a_100hz_tone_in_the_sub_band(self):
        b = M.band_db(sine(-10, f=100))
        self.assertEqual(max(b, key=b.get), "sub<120")


if __name__ == "__main__":
    unittest.main()
