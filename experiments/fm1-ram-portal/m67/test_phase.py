"""Boundary tests for the offline phase model."""

import unittest

import phase


class Layout(unittest.TestCase):
    def test_baseline(self):
        self.assertEqual((phase.DISJOINT, phase.PRIVATE), (39625, 29696))
        self.assertEqual(phase.DISJOINT - phase.PRIVATE, 9929)
        self.assertEqual(phase.PACKED - phase.SLOT, 1729)
        self.assertEqual(phase.STACKS, (("SSP", 0x9400, 0x9800),
                                        ("SP", 0x9800, 0xa800)))

    def test_pinned(self):
        rows, gap = phase.expansion(264)
        self.assertEqual(gap, 439)
        self.assertEqual([row.free() for row in rows],
                         [11855, 9144, 7488, 5980, 5980])
        self.assertEqual(rows[-1].spans, rows[-2].spans)
        self.assertEqual([row.free() for row in phase.resident()],
                         [7752, 6244, 6244])

    def test_target(self):
        self.assertEqual(phase.TARGET_PACKED - phase.SLOT, 1809)
        self.assertEqual(phase.placement().free(), 11607 + 168)
        rows, gap = phase.expansion(512)
        self.assertEqual(gap, 191)
        self.assertEqual([row.free() for row in rows],
                         [11607, 8896, 7240, 5732, 5732])
        self.assertIn(("stream", 0x4df7, 0x9200), rows[0].spans)

    def test_frontier(self):
        self.assertEqual(phase.expansion(700)[1], 3)
        for size in (-4, 0, 263, 704):
            with self.assertRaises(ValueError):
                phase.expansion(size)

    def test_high_water(self):
        for reserve in (264, 512):
            rows, _ = phase.expansion(reserve)
            with self.assertRaises(ValueError):
                phase.check_io(rows[-1])
        for row in list(phase.resident())[1:]:
            self.assertEqual(phase.check_io(row), 6244)

    def test_window(self):
        self.assertEqual(phase.dma_window(0x8e1c)[2], phase.TOP)
        for base in (0x75b4, 0x75b9, 0x8e20, 0xa800, 0x30000):
            with self.assertRaises(ValueError):
                phase.dma_window(base)

    def test_reject_alias_or_escape(self):
        rows, _ = phase.expansion(264)
        for lo, hi in ((0x20a0, 0x6f40), (0x6f40, 0x75b8),
                       (0x1fff, 0x2000), (0x9400, 0x9401), (0x3010, 0x3010)):
            with self.assertRaises(ValueError):
                phase.Phase("early", rows[0].spans + (("extra", lo, hi),)).free()


if __name__ == "__main__":
    unittest.main()
