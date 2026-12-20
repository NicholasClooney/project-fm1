import unittest
from pathlib import Path
import tempfile

import numpy as np

from . import build as b
from . import sweep_reverb as w


class SweepTest(unittest.TestCase):
    def test_grid_has_control_and_unique_keys(self):
        g = w.grid()
        self.assertEqual(g[0], w.CONTROL)
        self.assertEqual(len({w.key_of(c) for c in g}), len(g))
        self.assertLessEqual(len(g), 400)

    def test_fm1_labels(self):
        self.assertEqual(w.reproducible(w.CONTROL)[0], "cc")
        self.assertEqual(w.reproducible(dict(w.CONTROL, predelay=0.04))[0], "no")
        self.assertEqual(w.reproducible(dict(w.CONTROL, send_hpf=300))[0], "no")
        self.assertEqual(w.reproducible(dict(w.CONTROL, rt60=6.0))[0], "no")
        self.assertEqual(w.reproducible(dict(w.CONTROL, layer_hpf=250))[0], "cc+filter")

    def test_send_highpass_removes_low_tail(self):
        rng = np.random.default_rng(0)
        dry = rng.standard_normal(b.N) * 0.1
        n = b.N
        target, mask = dry.copy(), np.ones(n, bool)
        lo = lambda x: w.band_energy(x, 0, 300)
        a = w.render_layer(dry, w.CONTROL, target, mask)
        c = w.render_layer(dry, dict(w.CONTROL, send_hpf=600, layer_hpf=250), target, mask)
        self.assertLess(lo(c) / w.band_energy(c, 0, 1e9), lo(a) / w.band_energy(a, 0, 1e9))

    def test_run_skips_finished_cells_and_logs(self):
        n = 2000
        ctx = dict(dry=np.random.default_rng(1).standard_normal(n), anchor=np.zeros(n), orig=np.ones(n) * 0.1,
                   target=np.random.default_rng(2).standard_normal(n), mask=np.ones(n, bool), notes_mask=np.zeros(n, bool))
        ctx["notes_mask"][:1000] = True
        cells = [w.CONTROL, dict(w.CONTROL, rt60=3.0)]
        with tempfile.TemporaryDirectory() as d:
            p, calls = Path(d) / "c.jsonl", []
            score = lambda c, o: calls.append(1) or 2.0
            w.run(ctx, cells, score, path=p, log=lambda s: None)
            rows, _ = w.run(ctx, cells, score, path=p, log=lambda s: None)
            self.assertEqual(len(calls), 2)
            self.assertEqual(len(rows), 2)


if __name__ == "__main__":
    unittest.main()


class Round5GuardTest(unittest.TestCase):
    def test_refuses_foreign_round_dir(self):
        from . import build_round5 as r5
        with tempfile.TemporaryDirectory() as d:
            rd = Path(d) / "round5"
            (rd / "candidates").mkdir(parents=True)
            (rd / "mapping.json").write_text("{}")
            with self.assertRaises(SystemExit):
                r5.check_target(rd / "candidates", False)
            r5.check_target(rd / "candidates", True)
            (rd / r5.MARKER).write_text("x")
            r5.check_target(rd / "candidates", False)
