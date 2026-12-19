"""Tests for the D synth: each model renders finite audio from defaults, and the synth never reads the reference."""
import ast
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import models  # noqa: E402


class SynthTests(unittest.TestCase):
    def test_defaults_render_finite_and_nonsilent(self):
        for name, m in models.MODELS.items():
            low, high = m.render(models.defaults(m), 1)
            self.assertEqual(len(low), models.N, name)
            y = low + high
            self.assertTrue(np.all(np.isfinite(y)), name)
            self.assertGreater(np.abs(y).max(), 1e-3, name)

    def test_deterministic_for_a_seed(self):
        m = models.MODELS["hybrid"]
        a = m.render(models.defaults(m), 5)
        b = m.render(models.defaults(m), 5)
        self.assertTrue(np.array_equal(a[1], b[1]))

    def test_models_module_does_not_import_reference_code(self):
        tree = ast.parse(Path(models.__file__).read_text())
        names = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                names |= {a.name.split(".")[0] for a in n.names}
            elif isinstance(n, ast.ImportFrom):
                names.add(n.module.split(".")[0])
        self.assertLessEqual(names, {"numpy", "scipy"})


if __name__ == "__main__":
    unittest.main()
