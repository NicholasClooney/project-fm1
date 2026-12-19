import tempfile
import unittest
from pathlib import Path

import numpy as np

import timbre_stats as ts


class NoteRow(unittest.TestCase):
    def test_pure_tone_has_low_harmonics_and_a_centroid_near_the_pitch(self):
        sr = 44100
        t = np.arange(sr) / sr
        x = np.sin(2 * np.pi * 440 * t) * np.exp(-3 * t)
        r = ts.note_row(x, sr, dict(start_s=0.0, dur_s=0.8, midi=69, vel=80))
        self.assertLess(abs(r[4] - 440), 60)
        self.assertLess(r[8], -30)  # h2 relative to the fundamental
        self.assertGreater(r[6], 0.1)  # decays to -6 dB after at least 100 ms

    def test_silence_gives_no_row(self):
        self.assertIsNone(ts.note_row(np.zeros(44100), 44100, dict(start_s=0, dur_s=0.5, midi=60, vel=50)))


if __name__ == "__main__":
    unittest.main()
