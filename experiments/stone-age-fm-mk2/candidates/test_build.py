"""Light tests for candidates.build (no Samgir zip needed). Run from experiments/stone-age-fm-mk2:
python -m unittest candidates.test_build"""
import unittest

import numpy as np

from . import build


class BuildTest(unittest.TestCase):
    def test_window_is_fixed(self):
        self.assertEqual(build.N, 107979)
        self.assertEqual(build.START, 647868)

    def test_window_rejects_short_audio(self):
        with self.assertRaises(AssertionError):
            build.window(np.zeros(build.START + 10))

    def test_midi_notes_reads_one_note(self):
        track = bytes([0, 0x90, 60, 100, 0x60, 0x80, 60, 0, 0, 0xFF, 0x2F, 0])
        self.assertEqual(build.midi_notes(track), [(0, 60, 96, 100)])

    def test_finalize_equal_rms_no_clip(self):
        rng = np.random.default_rng(0)
        ref = rng.standard_normal(1000) * 0.1
        clips, r, _ = build.finalize({"a": rng.standard_normal(1000) * 3, "b": ref * 0.2}, ref)
        rs = {build.rms(v) for v in list(clips.values()) + [r]}
        self.assertLess(max(rs) - min(rs), 1e-9)
        self.assertLessEqual(max(np.abs(v).max() for v in clips.values()), 0.97 + 1e-9)


if __name__ == "__main__":
    unittest.main()
