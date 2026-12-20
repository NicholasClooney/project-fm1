import unittest

import numpy as np

from targets import align

SR = align.SR
PRE, CORE = int(0.05 * SR), int(0.12 * SR)


def note(f0, n, decay=8.0):
    t = np.arange(n) / SR
    return sum(np.sin(2 * np.pi * k * f0 * t) / k for k in range(1, 6)) * np.exp(-decay * t)


def snippet(rng, onset_shift, noise, total):
    """A note starting `onset_shift` samples after the PRE point, buried in noise."""
    x = rng.normal(0, noise, total)
    n = np.zeros(total)
    s = PRE + onset_shift
    n[s: s + 8000] = note(440.0, 8000)[: max(0, min(8000, total - s))] if s < total else 0
    return (x + n)[:, None] * np.ones((1, 2))


class AlignTest(unittest.TestCase):
    def test_recovers_known_shifts(self):
        rng = np.random.default_rng(0)
        total = CORE + 2 * PRE
        shifts = [-300, -120, 0, 80, 250, 400]
        white = [align.whiten(snippet(rng, s, 0.05, total).mean(axis=1)) for s in shifts]
        lags, corrs, members, _ = align.refine(white, PRE, CORE, 0.2, groups=list("abcdef"))
        rel = (lags - PRE)
        # shifts are recovered up to one common offset
        err = (rel - np.array(shifts)) - np.median(rel - np.array(shifts))
        self.assertLess(np.abs(err).max(), 8)
        self.assertGreaterEqual(members.sum(), 5)

    def test_unrelated_noise_is_not_a_member(self):
        rng = np.random.default_rng(1)
        total = CORE + 2 * PRE
        good = [align.whiten(snippet(rng, s, 0.05, total).mean(axis=1)) for s in (0, 50, -50, 100)]
        junk = align.whiten(rng.normal(0, 0.2, total))
        _, corrs, members, _ = align.refine(good + [junk], PRE, CORE, 0.3, groups=list("abcde"))
        self.assertFalse(members[-1])
        self.assertTrue(members[:4].all())

    def test_coherence_average_keeps_agreeing_partials_and_drops_noise(self):
        rng = np.random.default_rng(2)
        n = 4096
        clean = note(440.0, n)[:, None] * np.ones((1, 2))
        sources = [clean + rng.normal(0, 0.6, (n, 2)) for _ in range(8)]
        out, coh = align.coherence_average(sources)
        err_mean = np.sqrt(np.mean((np.mean(sources, axis=0) - clean) ** 2))
        err_mask = np.sqrt(np.mean((out - clean) ** 2))
        self.assertLess(err_mask, err_mean)

    def test_robust_mean_ignores_outlier(self):
        stack = np.ones((10, 5))
        stack[0] = 100
        self.assertTrue(np.allclose(align.robust_mean(stack), 1))

    def test_unit_gain(self):
        t = np.sin(np.arange(100) / 5.0)
        self.assertTrue(np.allclose(align.unit_gain(3 * t, t), t))


if __name__ == "__main__":
    unittest.main()
