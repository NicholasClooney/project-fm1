"""Tests for the M24 layer synth: no data files needed, no audio output, no windows."""
import ast
import json
import unittest
from pathlib import Path

import numpy as np

from .synth import layers as L

SR = 44100
N = int(0.16 * SR)


class LayerTests(unittest.TestCase):
    def params(self):
        return {n: L.load_params(n) for n in L.LAYERS}

    def test_each_layer_renders_finite_nonsilent(self):
        for n, p in self.params().items():
            y = L.render_layer(n, p, N, SR)
            self.assertEqual(len(y), N, n)
            self.assertTrue(np.all(np.isfinite(y)), n)
            self.assertGreater(np.abs(y).max(), 1e-3, n)

    def test_deterministic(self):
        for n, p in self.params().items():
            np.testing.assert_array_equal(L.render_layer(n, p, N, SR), L.render_layer(n, p, N, SR))

    def test_layers_are_independent(self):
        p = self.params()
        mix, parts = L.render_hit(p, N, SR)
        np.testing.assert_allclose(mix, sum(parts.values()))
        solo = L.render_layer("body", p["body"], N, SR)
        np.testing.assert_array_equal(parts["body"], solo)

    def test_gain_and_sub_pitch_scale(self):
        p = self.params()
        a, _ = L.render_hit({"click": p["click"]}, N, SR)
        b, _ = L.render_hit({"click": p["click"]}, N, SR, {"click": -6.0})
        np.testing.assert_allclose(b, a * 10 ** (-6 / 20))
        lo = L.render_sub(p["sub"], N, SR)
        hi = L.render_sub(p["sub"], N, SR, 87 / 64)
        zc = lambda y: np.sum(np.diff(np.sign(y[int(.03 * SR):int(.09 * SR)])) != 0)
        self.assertGreater(zc(hi), zc(lo) * 1.2)

    def test_band_weights_partition_of_unity(self):
        f = np.linspace(400, 9000, 200)
        w = L.band_weights(f, [350, 650, 1000, 1500, 2200, 3200, 4600, 6500, 9000])
        np.testing.assert_allclose(w.sum(0), 1.0, atol=1e-9)

    def test_end_gate_silences_the_tail(self):
        p = self.params()
        y = L.render_body(p["body"], N, SR)
        self.assertLess(np.abs(y[int(0.12 * SR):]).max(), 1e-6)

    def test_param_files_match_stack_and_accent(self):
        stack = L.load_params("stack")["versions"]
        for name, v in stack.items():
            self.assertTrue(set(v["layers"]) <= set(L.LAYERS), name)
        acc = L.load_params("accent")
        self.assertEqual(len(acc["hits"]), 7)
        for h in acc["hits"]:
            self.assertEqual(set(h["gain_db"]), set(L.LAYERS))

    def test_synth_never_reads_audio(self):
        src = (Path(L.__file__)).read_text()
        names = {n.id for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Name)} | \
                {a.name for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        for bad in ("wavfile", "analysis", "soundfile", "fit"):
            self.assertNotIn(bad, names)


if __name__ == "__main__":
    unittest.main()
