"""Tests for candidates.space and candidates.search_space (synthetic audio, injected clock)."""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from . import build as b
from . import search_space as ss
from . import space as sp


def tone(f, n=b.N, amp=1.0):
    return amp * np.sin(2 * np.pi * f * np.arange(n) / b.SR)


class Level(unittest.TestCase):
    def test_gain_matches_the_high_band_energy_in_closed_form(self):
        target, layer = tone(2000, amp=0.5), tone(2000, amp=0.05) + tone(200, amp=1)  # lows are ignored
        mask = np.ones(b.N, bool)
        g = sp.level_gain(layer, target, mask)
        self.assertAlmostEqual(g / 10.0, 1.0, delta=0.05)
        self.assertAlmostEqual(sp.hi_energy(g * layer, mask=mask) / sp.hi_energy(target, mask=mask), 1.0, places=3)

    def test_note_mask_covers_the_note_and_its_tail(self):
        m = sp.note_mask([(round(b.TICKS_PER_SEC), 70, round(0.5 * b.TICKS_PER_SEC), 90)], b.N)
        self.assertFalse(m[int(0.9 * b.SR)])
        self.assertTrue(m[int(1.2 * b.SR)] and m[int(1.7 * b.SR)])
        self.assertFalse(m[int(2.0 * b.SR)])


class Space(unittest.TestCase):
    def test_dry_params_leave_the_layer_untouched(self):
        x = tone(1500)
        np.testing.assert_allclose(sp.apply_space(x, sp.DRY), x)

    def test_reverb_extends_a_click_and_wet_sets_the_ratio(self):
        x = np.zeros(b.N)
        x[1000] = 1.0
        out = sp.apply_space(x, dict(sp.DRY, wet=0.5, rt60=1.0))
        self.assertGreater(np.abs(out[int(0.5 * b.SR):]).max(), 0.0)
        tail = out - x
        self.assertAlmostEqual(np.sqrt(np.mean(tail ** 2)) / np.sqrt(np.mean(x ** 2)), 0.5, places=2)

    def test_predelay_delays_the_tail(self):
        ir = sp.reverb_ir(b.SR, 1.0, 0.1, 0.0)
        self.assertLess(float(np.abs(ir[:int(0.09 * b.SR)]).max()), 1e-9)

    def test_clip_free_only_ignores_non_fm1_params(self):
        q = sp.clip_params(dict(predelay=0.1, shelf_db=6, wet=0.5), free_only=True)
        self.assertEqual((q["predelay"], q["shelf_db"], q["wet"]), (0.0, 0.0, 0.5))


class Search(unittest.TestCase):
    def test_run_stops_on_the_injected_clock_and_resumes_from_the_cache(self):
        class Scorer:
            def score(self, x):
                return dict(loss=float(np.abs(x).mean()), lsd_db=0, onset_corr=0, chroma_cos=0)
        ctx = dict(dry=tone(1500), anchor=np.zeros(b.N), target=tone(1500), mask=np.ones(b.N, bool), scorer=Scorer())
        ticks = iter(range(0, 10000, 100))
        old = ss.OUT
        self.addCleanup(setattr, ss, "OUT", old)
        with tempfile.TemporaryDirectory() as d:
            ss.OUT = Path(d)
            first = ss.run(ctx, "t", 1, False, clock=lambda: next(ticks))
            n = len(first)
            self.assertGreaterEqual(n, 60)
            again = ss.run(ctx, "t", 1, False, clock=lambda: next(ticks))
            self.assertGreaterEqual(len(again), n)
            self.assertEqual(first[0]["loss"] >= again[0]["loss"], True)


if __name__ == "__main__":
    unittest.main()
