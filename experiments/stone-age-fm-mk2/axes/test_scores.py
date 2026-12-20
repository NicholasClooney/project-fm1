import unittest

import numpy as np

from candidates import build as b
from . import scores as sc

T = np.arange(b.N) / b.SR


def tone_stem(notes):
    x = np.zeros(b.N)
    for n in notes:
        m = (T >= n["start_s"]) & (T < n["start_s"] + n["dur_s"])
        f = sc.midi_hz(n["midi"])
        x[m] += sum(np.sin(2 * np.pi * f * h * T[m]) / h for h in (1, 2, 3)) * np.exp(-2 * (T[m] - n["start_s"]))
    return x


NOTES = [dict(start_s=0.2 + 0.9 * i, dur_s=0.8, midi=m, vel=80) for i, m in enumerate((60, 64, 67, 72))]


class AxesTest(unittest.TestCase):
    def setUp(self):
        self.stem = tone_stem(NOTES)
        self.t = sc.Target(self.stem, NOTES)

    def test_same_signal_scores_zero_on_every_axis(self):
        out, _ = sc.score_all(self.t, self.stem)
        self.assertLess(out["notes"], 0.35)  # silent frames between the notes have no chroma
        self.assertLess(out["timbre"], 1e-3)
        self.assertLess(out["level"], 1e-3)
        self.assertLess(out["space"], 1e-3)

    def test_gain_moves_only_level(self):
        out, det = sc.score_all(self.t, self.stem * 2)
        self.assertAlmostEqual(out["level"], 6.02, places=1)
        self.assertAlmostEqual(det["level_db"], 6.02, places=1)
        self.assertLess(out["timbre"], 1e-3)
        self.assertLess(out["notes"], 0.35)

    def test_wrong_pitches_hurt_notes(self):
        wrong = tone_stem([dict(n, midi=n["midi"] + 1) for n in NOTES])
        self.assertGreater(sc.score_all(self.t, wrong)[0]["notes"], 0.1)

    def test_different_harmonics_hurt_timbre_not_level_much(self):
        thin = np.zeros(b.N)
        for n in NOTES:
            m = (T >= n["start_s"]) & (T < n["start_s"] + n["dur_s"])
            thin[m] += np.sin(2 * np.pi * sc.midi_hz(n["midi"]) * T[m]) * np.exp(-2 * (T[m] - n["start_s"]))
        self.assertGreater(sc.score_all(self.t, thin)[0]["timbre"], 1.0)

    def test_decay_stats_reads_an_exponential_tail(self):
        env = np.exp(-6.9 * T / 1.0) * np.random.default_rng(0).standard_normal(b.N)  # rt60 1 s
        env = np.tile(env[:b.SR], 5)[:b.N]
        rt, _ = sc.decay_stats(env)
        self.assertAlmostEqual(rt, 1.0, delta=0.3)

    def test_width_stats(self):
        rng = np.random.default_rng(1)
        a, c = rng.standard_normal(b.N), rng.standard_normal(b.N)
        mono = sc.width_stats(np.stack([a, a]))
        wide = sc.width_stats(np.stack([a, c]))
        self.assertGreater(mono["corr"], 0.999)
        self.assertLess(mono["side_hi_db"], -60)
        self.assertLess(abs(wide["corr"]), 0.05)
        self.assertGreater(wide["side_hi_db"], -1)

    def test_stereo_target_scores_side_in_space(self):
        rng = np.random.default_rng(2)
        wide = np.stack([self.stem, self.stem + 0.2 * rng.standard_normal(b.N)])
        t = sc.Target(wide, NOTES)
        same = sc.score_all(t, wide)[0]["space"]
        mono = sc.score_all(t, self.stem)[0]["space"]  # a mono layer against a wide stem
        self.assertLess(same, 1e-3)
        self.assertGreater(mono, 1.0)

    def test_exposure_falls_back_when_too_few_notes_are_exposed(self):
        rest = self.stem * 100  # the rest of the mix swamps the stem everywhere
        t = sc.Target(self.stem, NOTES, rest=rest)
        self.assertTrue(t.fallback)
        self.assertEqual(sum(t.exposed), len(NOTES))


if __name__ == "__main__":
    unittest.main()
