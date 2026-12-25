"""Tests for t1_sample_onsets.py.

    scratch/venv/bin/python -I -m unittest discover -s tools -p 'test_t1_sample_onsets.py'

The last test compares the committed note list with the original. It needs
the original (T1_ORIGINAL, or scratch/m90/orig/t1_lossless_44k.wav) and the
sample banks, both local only, and is skipped without them.
"""
import os
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t1_sample_drums as drums
import t1_sample_onsets as onsets

SR = drums.SR
ROOT = Path(__file__).resolve().parent.parent
ORIGINAL = Path(os.environ.get("T1_ORIGINAL", ROOT / "scratch" / "m90" / "orig" / "t1_lossless_44k.wav"))
KIT = ROOT / "drums" / "t1-samples" / "kit.json"
NOTES = ROOT / "drums" / "t1-samples" / "t1_drums_notes.json"
MISSING = 2  # hits of the original a bar may lack in one band
ALL_MISSING = 0.07  # share of the original's hits a band may lack over the drum-only bars
ALL_EXTRA = 0.12  # share of hits a band may have too many
CLOSED = ((30, 260), (200, 800), (330, 3300))  # bands where the layer has the original's hits
OPEN = ((30, 88), (1500, 11000), (7000, 11000))  # bands that still lack hits (see docs/research/t1-sample-drums.md)


def hit(freq, level=1.0, seconds=0.12):
    t = np.arange(int(seconds * SR)) / SR
    return level * np.sin(2 * np.pi * freq * t) * np.exp(-t / 0.03)


def track(hits, bars=2):
    """Mono signal with a decaying 500 Hz hit at each (bar, step, level)."""
    x = np.zeros(bars * drums.BAR + SR)
    for bar, step, level in hits:
        a = drums.hit_pos(bar, step)
        h = hit(500, level)
        x[a:a + len(h)] += h
    return x


class Onsets(unittest.TestCase):
    def test_every_hit_is_found_near_its_step(self):
        steps = [(1, 0, 1.0), (1, 3, 0.6), (1, 8, 1.0), (2, 4, 0.8), (2, 15, 1.0)]
        found, _ = onsets.onsets(track(steps), 200, 800)
        self.assertEqual([onsets.place(p)[:2] for p, _ in found], [s[:2] for s in steps])
        for p, _ in found:
            self.assertLess(abs(onsets.place(p)[2]), 15)

    def test_a_band_without_the_sound_has_no_hits(self):
        found, _ = onsets.onsets(track([(1, 0, 1.0), (1, 8, 1.0)]), 200, 800, scale=None)
        high, _ = onsets.onsets(track([(1, 0, 1.0), (1, 8, 1.0)]), 7000, 11000, scale=100.0)
        self.assertEqual((len(found), len(high)), (2, 0))

    def test_a_stroke_between_two_steps_is_placed_after_the_earlier_one(self):
        x = track([(1, 2, 1.0)])
        a = drums.hit_pos(1, 2) + int(0.09 * SR)
        x[a:a + len(hit(500))] += hit(500)
        found, _ = onsets.onsets(x, 200, 800)
        bar, step, late = onsets.place(found[-1][0])
        self.assertEqual((bar, step), (1, 2))
        self.assertLess(abs(late - 90), 20)

    def test_a_hit_just_before_the_bar_line_belongs_to_the_next_bar(self):
        self.assertEqual(onsets.place(drums.BAR - 200)[:2], (2, 0))


class Compare(unittest.TestCase):
    def test_equal_patterns_have_nothing_missing_or_extra(self):
        steps = [(1, 0, 1.0), (1, 6, 0.7), (2, 3, 1.0)]
        result = onsets.compare(track(steps), track(steps), 200, 800, bars=(1, 2))
        self.assertEqual([(b["original"], b["ours"], b["missing"], b["extra"]) for b in result.values()],
                         [(2, 2, [], []), (1, 1, [], [])])

    def test_a_dropped_hit_is_reported_with_its_bar_and_step(self):
        original = track([(1, 0, 1.0), (1, 6, 1.0), (2, 3, 1.0)])
        ours = track([(1, 0, 1.0), (2, 3, 1.0)])
        result = onsets.compare(original, ours, 200, 800, bars=(1, 2))
        self.assertEqual([h[:2] for h in result[1]["missing"]], [(1, 6)])
        self.assertEqual((result[1]["original"], result[1]["ours"], result[2]["missing"]), (2, 1, []))

    def test_a_hit_played_far_too_quietly_counts_as_missing(self):
        original = track([(1, 0, 1.0), (1, 6, 1.0)])
        ours = track([(1, 0, 1.0), (1, 6, 0.01)])
        self.assertEqual([h[:2] for h in onsets.compare(original, ours, 200, 800, bars=(1,))[1]["missing"]], [(1, 6)])

    def test_a_hit_the_original_lacks_is_extra(self):
        original = track([(1, 0, 1.0)])
        ours = track([(1, 0, 1.0), (1, 10, 1.0)])
        self.assertEqual([h[:2] for h in onsets.compare(original, ours, 200, 800, bars=(1,))[1]["extra"]], [(1, 10)])

    def test_only_the_asked_bars_are_reported(self):
        result = onsets.compare(track([(1, 0, 1.0), (2, 0, 1.0)]), track([(1, 0, 1.0)]), 200, 800, bars=(1,))
        self.assertEqual(list(result), [1])


def local_audio():
    try:
        return ORIGINAL.exists() and all((drums.BANK_DIR / b["file"]).exists() for b in drums.Kit(KIT, check=False).data["banks"].values())
    except Exception:
        return False


@unittest.skipUnless(local_audio(), "needs the original and the sample banks, which are local only")
class Layer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import soundfile as sf
        original, sr = sf.read(ORIGINAL)
        assert sr == SR
        kit = drums.Kit(KIT)
        layer = kit.layer(drums.load_notes(NOTES), drums.BARS * drums.BAR + SR)
        cls.result = onsets.report(original.mean(axis=1), layer.mean(axis=1))

    def wrong(self, bands, extra=False):
        out = []
        for lo, hi in bands:
            bars = self.result[(lo, hi)]
            total = sum(b["original"] for b in bars.values())
            missing = sum(len(b["missing"]) for b in bars.values())
            if missing > ALL_MISSING * total:
                out.append("%d-%d Hz: %d of the original's %d hits are missing" % (lo, hi, missing, total))
            more = sum(len(b["extra"]) for b in bars.values())
            if extra and more > ALL_EXTRA * total:
                out.append("%d-%d Hz: %d hits too many against the original's %d" % (lo, hi, more, total))
            for bar, b in bars.items():
                if len(b["missing"]) > MISSING:
                    out.append("%d-%d Hz bar %d: original %d, ours %d, missing %s" % (
                        lo, hi, bar, b["original"], b["ours"], " ".join("s%d%+dms" % h[1:3] for h in b["missing"])))
        return out

    def test_the_layer_has_the_originals_hits_in_the_low_and_middle_bands_of_every_drum_only_bar(self):
        wrong = self.wrong(CLOSED)
        self.assertEqual(wrong, [], "\n" + "\n".join(wrong))

    @unittest.expectedFailure  # open: the sub thump of the low drum, and hat strokes above 1.5 kHz
    def test_the_layer_has_the_originals_hits_in_the_sub_and_high_bands(self):
        wrong = self.wrong(OPEN)
        self.assertEqual(wrong, [], "\n" + "\n".join(wrong))

    @unittest.expectedFailure  # open: the low band has about 30% more hits than the original
    def test_the_layer_has_no_more_hits_than_the_original(self):
        wrong = [w for w in self.wrong(CLOSED + OPEN, extra=True) if "too many" in w]
        self.assertEqual(wrong, [], "\n" + "\n".join(wrong))


if __name__ == "__main__":
    unittest.main()
