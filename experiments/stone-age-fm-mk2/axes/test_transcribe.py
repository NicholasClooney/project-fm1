import unittest

from . import heldout, transcribe as tr


def n(t, m, d=0.3):
    return dict(start_s=t, dur_s=d, midi=m, vel=80)


class TranscribeTest(unittest.TestCase):
    def test_octave_tolerant_counts_octave_errors(self):
        ref = [n(0.0, 53), n(1.0, 55)]
        est = [n(0.01, 65), n(1.02, 55)]  # first is an octave up
        r = tr.compare(est, ref)
        self.assertAlmostEqual(r["exact"][2], 0.5)
        self.assertAlmostEqual(r["octave_tolerant"][2], 1.0)
        self.assertAlmostEqual(r["pitch_class"][2], 1.0)

    def test_octave_same_rejects_other_intervals(self):
        self.assertFalse(tr.octave_same(n(0, 60), n(0, 67)))
        self.assertTrue(tr.octave_same(n(0, 60), n(0, 72)))

    def test_window_notes_rebases_and_filters(self):
        from candidates import build as b
        lo = b.START / b.SR + 1 * b.SECONDS
        notes = [n(lo - 1, 60), n(lo + 0.5, 62), n(lo + b.SECONDS + 0.1, 64)]
        got = heldout.window_notes(notes, 1)
        self.assertEqual([x["midi"] for x in got], [62])
        self.assertAlmostEqual(got[0]["start_s"], 0.5)


if __name__ == "__main__":
    unittest.main()
