import unittest

import numpy as np

from tools.marinas import score as S

SR = 22050


def tone(f, dur=1.0, decay=3.0, amp=0.5):
    t = np.arange(int(dur * SR)) / SR
    return amp * np.sin(2 * np.pi * f * t) * np.exp(-decay * t)


def clicks(times, dur=2.0):
    x = np.zeros(int(dur * SR))
    rng = np.random.default_rng(1)
    for t in times:
        i = int(t * SR)
        x[i:i + 400] += rng.normal(size=400) * np.exp(-np.arange(400) / 80)
    return x


class ScoreTests(unittest.TestCase):
    def test_keys_and_identity(self):
        x = tone(440) + tone(660)
        s = S.score(x, x, SR)
        self.assertEqual(tuple(s), S.METRIC_KEYS)
        for k, v in s.items():
            self.assertAlmostEqual(v, 0.0, places=6, msg=k)

    def test_pitch_error_detected_in_pitch_only(self):
        a, b = tone(440), tone(440 * 2 ** (100 / 1200))
        s = S.score(a, b, SR)
        self.assertGreater(s["pitch_traj"], 60)
        self.assertLess(s["pitch_traj"], 140)
        self.assertLess(S.score(a, a, SR)["pitch_traj"], 5)

    def test_onset_timing(self):
        a, b = clicks([0.2, 0.7, 1.2]), clicks([0.2, 0.7, 1.2])
        shifted = clicks([0.4, 0.95, 1.5])
        self.assertLess(S.score(a, b, SR)["onset"], 1e-6)
        self.assertGreater(S.score(a, shifted, SR)["onset"], 0.5)

    def test_decay_env(self):
        a, b = tone(440, decay=2), tone(440, decay=12)
        self.assertGreater(S.score(a, b, SR)["decay_env"], S.score(a, tone(440, decay=2.2), SR)["decay_env"])

    def test_harmonic_ratio_tone_vs_noise(self):
        rng = np.random.default_rng(0)
        a = tone(440, decay=0.5, dur=2)
        n = rng.normal(size=len(a)) * 0.1
        self.assertGreater(S.score(a, n, SR)["harmonic_ratio"], 0.3)

    def test_spec_and_perceptual_gain(self):
        a = tone(440) + tone(1320, amp=0.2)
        lo, hi = S.score(a, a * 0.8, SR), S.score(a, a * 0.25, SR)
        self.assertGreater(hi["multiscale_spec"], lo["multiscale_spec"])
        self.assertGreater(hi["multiscale_spec"], 0.3)
        self.assertGreater(hi["perceptual"], lo["perceptual"])

    def test_mask_ignores_region(self):
        a = tone(440, dur=2, decay=0.5)
        b = a.copy()
        b[SR:] = tone(900, dur=1, decay=0.5)
        mask = np.ones(len(a))
        mask[SR - 2000:] = 0
        self.assertGreater(S.score(a, b, SR)["pitch_traj"], 100)
        self.assertLess(S.score(a, b, SR, mask)["pitch_traj"], 5)
        self.assertLess(S.score(a, b, SR, mask)["multiscale_spec"], S.score(a, b, SR)["multiscale_spec"])

    def test_length_mismatch_and_stereo(self):
        a = tone(440)
        self.assertEqual(tuple(S.score(a, a[:-500], SR)), S.METRIC_KEYS)
        self.assertEqual(tuple(S.score(np.stack([a, a], 1), a, SR)), S.METRIC_KEYS)

    def test_silence(self):
        z = np.zeros(SR)
        s = S.score(z, z, SR)
        self.assertTrue(all(np.isfinite(v) for v in s.values()))

    def test_equal_loudness(self):
        a = tone(440, decay=1) + tone(880, decay=1, amp=0.1)
        b = tone(2000, decay=1, amp=0.05)
        a2, b2 = S.equal_loudness(a, b, SR)
        self.assertAlmostEqual(S.loudness_db(a2, SR), S.loudness_db(b2, SR), delta=0.1)
        loud = tone(440, decay=0.1, amp=0.9) * 3
        a3, b3 = S.equal_loudness(loud, b, SR)
        self.assertLessEqual(max(abs(a3).max(), abs(b3).max()), 0.98 + 1e-9)
        self.assertAlmostEqual(S.loudness_db(a3, SR), S.loudness_db(b3, SR), delta=0.1)
        outs = S.match_loudness([a, b, a * 0.1], SR)
        lv = [S.loudness_db(o, SR) for o in outs]
        self.assertLess(max(lv) - min(lv), 0.1)


if __name__ == "__main__":
    unittest.main()
