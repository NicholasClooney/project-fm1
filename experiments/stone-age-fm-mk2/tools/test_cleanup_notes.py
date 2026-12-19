"""Tests for tools/cleanup_notes.py: pure steps on synthetic notes, caching with an injected clock."""
import tempfile
import unittest
from pathlib import Path

import cleanup_notes as cn
import compare_v7


def note(t, midi, vel=80, dur=0.3):
    return dict(start_s=t, dur_s=dur, midi=midi, vel=vel)


class StepsTest(unittest.TestCase):
    P = cn.Params()

    def test_snap_moves_a_late_note_to_the_detected_onset_and_keeps_its_end(self):
        out, lag = cn.snap([note(1.07, 60, dur=0.3)], [1.0], self.P)
        self.assertAlmostEqual(out[0]["start_s"], 1.0)
        self.assertAlmostEqual(out[0]["start_s"] + out[0]["dur_s"], 1.37)
        self.assertAlmostEqual(lag, 0.07)

    def test_snap_without_an_onset_uses_the_median_lag(self):
        out, _ = cn.snap([note(1.06, 60), note(2.06, 62), note(5.06, 64)], [1.0, 2.0], self.P)
        self.assertAlmostEqual(out[2]["start_s"], 5.0)

    def test_snap_ignores_onsets_out_of_range(self):
        out, _ = cn.snap([note(1.0, 60)], [1.5], self.P)
        self.assertAlmostEqual(out[0]["start_s"], 1.0)

    def test_harmonics_drop_the_octave_and_the_twelfth_above_a_stronger_note(self):
        notes = [note(1, 48, 90), note(1.01, 60, 70), note(1.0, 67, 60), note(1.0, 55, 50)]
        self.assertEqual(sorted(n["midi"] for n in cn.drop_harmonics(notes, self.P)), [48, 55])

    def test_harmonics_keep_a_louder_upper_note_and_other_onsets(self):
        notes = [note(1, 48, 60), note(1, 60, 90), note(2, 48, 90), note(3, 60, 70)]
        self.assertEqual(len(cn.drop_harmonics(notes, self.P)), 4)

    def test_threshold(self):
        kept = cn.threshold([note(0, 60, 39), note(1, 62, 40)], self.P)
        self.assertEqual([n["midi"] for n in kept], [62])

    def test_clean_reports_counts(self):
        notes = [note(1.05, 48, 90), note(1.05, 60, 70), note(2.0, 50, 10)]
        out, rep = cn.clean(notes, [1.0], self.P)
        self.assertEqual((rep["raw"], rep["after_harmonics"], rep["kept"]), (3, 2, 1))
        self.assertEqual(len(out), 1)


class RunTest(unittest.TestCase):
    def test_run_all_caches_per_stem_and_reports_elapsed_from_the_clock(self):
        ticks = iter(range(0, 1000, 5))
        calls, lines = [], []
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            folder = root / "stems" / "abc"
            for sub, name, data in (("midi", "other.mid", b"m"), ("stems", "other.wav", b"w")):
                (folder / sub).mkdir(parents=True, exist_ok=True)
                (folder / sub / name).write_bytes(data)

            def detect(wav, p):
                calls.append(wav)
                return [1.0]

            kw = dict(stems_dir=root / "stems", out=root / "out", clock=lambda: next(ticks), log=lines.append,
                      load=lambda f, s: [note(1.06, 60)], detect=detect)
            first = cn.run_all({"x": "abc"}, ["other"], cn.Params(), **kw)
            second = cn.run_all({"x": "abc"}, ["other"], cn.Params(), **kw)
            self.assertEqual(first, second)
            self.assertEqual(len(calls), 1)
            self.assertIn("5.0s", lines[0])
            self.assertIn("cached", lines[1])
            cn.run_all({"x": "abc"}, ["other"], cn.Params(min_vel=0), **kw)
            self.assertEqual(len(calls), 2)  # new parameters, new cache entry


class CompareTest(unittest.TestCase):
    def test_stats_counts_matched_extra_missing(self):
        s = compare_v7.stats([note(0.0, 60), note(1.0, 62), note(3.0, 64)], [note(0.02, 60), note(1.0, 63), note(2.0, 65)])
        self.assertEqual(s["onset"], dict(matched=2, extra=1, missing=1))
        self.assertEqual(s["exact"], dict(matched=1, extra=2, missing=2))


if __name__ == "__main__":
    unittest.main()
