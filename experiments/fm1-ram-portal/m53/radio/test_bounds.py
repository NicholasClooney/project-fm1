from dataclasses import replace
from itertools import repeat
import unittest

from bounds import Block, Sample, abort, slack, vco_trace, window


SLOTS = {"rx0": (0x198, 264), "rx1": (0x2B4, 264),
         "tx0": (0x3D0, 256), "tx1": (0x4E4, 256)}
CLEAN = Sample(0, False, dma_idle=True)


class Bounds(unittest.TestCase):
    def test_map(self):
        self.assertEqual(window(0x3060, SLOTS)["tx1"][1], 0x3644)
        self.assertEqual(window(0x8E1C, SLOTS)["tx1"][1], 0x9400)
        for base in (0x305C, 0x3061, 0x8E20, 0xA830, 0x16800, 0x7FE00):
            with self.assertRaises(Block):
                window(base, SLOTS)

    def test_descriptor(self):
        for key, (p, n) in SLOTS.items():
            for bad in [(p - 20, n), (p + 65536, n), (p, n + 1), SLOTS["rx1" if key == "rx0" else "rx0"]]:
                with self.assertRaises(Block):
                    window(0x3060, {**SLOTS, key: bad})
        with self.assertRaises(Block):
            window(0x3060, SLOTS, 0x40)

    def test_deadlines(self):
        for connect, deadline in [(True, 1250), (False, 7500)]:
            costs = dict(visibility=10, contention=30, service=40, commit=10, guard=10)
            self.assertEqual(slack(connect, gap=deadline-101, **costs), 1)
            for gap in (deadline-100, deadline, None, -1):
                with self.assertRaises(Block):
                    slack(connect, gap=gap, **costs)

    def test_abort_wrap(self):
        samples = [Sample(0xFFFFFFFF, True), replace(CLEAN, primary=0x101),
                   replace(CLEAN, tick=1)]
        self.assertEqual(abort(samples, 0xFFFFFFFF, 3, 3), "MODEL ONLY: discarded")
        for i in range(3):
            with self.assertRaises(Block):
                abort(samples[:i] + [replace(samples[i], reset=True)], 0xFFFFFFFF, 3, 3)
        with self.assertRaises(Block):
            abort(samples, 0xFFFFFFFF, 2, 3)

    def test_quarantine(self):
        for fault in (dict(primary=1), dict(primary=256), dict(secondary=1),
                      dict(flag=True), dict(busy=True), dict(dma_idle=False)):
            with self.assertRaises(Block):
                abort([CLEAN, replace(CLEAN, **fault)], 0, 10, 2)
        for busy in (False, True):
            with self.assertRaisesRegex(Block, "poll cap"):
                abort(repeat(Sample(0, busy)), 0, 10, 8)
        for ticks in ([2, 1], [0], [0, 10]):
            with self.assertRaises(Block):
                abort([replace(CLEAN, tick=t) for t in ticks], 0, 10, 2)

    def test_vco(self):
        prefix = [(n, "low", 2, 2, 50) for n in (31, 47, 55, 59, 61, 62)]
        last = (63, "in_range", 2, 2, 50)
        vco_trace(prefix + [last])
        for tail in ([], [last, last], [(63, "low", 2, 2, 50)],
                     [(63, "timeout", 2, 2, 50)], [(63, "both", 2, 2, 50)],
                     [(62, "in_range", 2, 2, 50)], [(63, "in_range", 2, 2, 49)],
                     [(63, "in_range", 1, 2, 50)], [(63, "in_range", 2, 1, 50)]):
            with self.assertRaises(Block):
                vco_trace(prefix + tail)
