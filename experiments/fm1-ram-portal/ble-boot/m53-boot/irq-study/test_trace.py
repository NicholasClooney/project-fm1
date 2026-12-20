"""Emit a wholly synthetic fixture when run directly."""
import json
import unittest

from check_trace import check, unique
from model import Block


def fixture():
    resets = {}
    for kind in ("cold", "software", "watchdog"):
        words = [0, 0] if kind == "cold" else [2, 3]
        rows = {phase: words + [0]*5 for phase in ("entry", "rti", "mask", "handoff")}
        rows["init"] = [1, 1, 0, 0, 0, 0, 0]
        for phase in ("pre", "attached"):
            rows[phase] = [2, 3, 1, 3, 0, 0, 0]
        resets[kind] = rows
    slots = {"rx0": [408, 264], "rx1": [692, 264],
             "tx0": [976, 256], "tx1": [1252, 256]}
    runs = {}
    for i, (slot, (offset, capacity)) in enumerate(slots.items()):
        t = 10*i
        runs[slot] = {"times": [t, t+4, t+5, t+7, 1, 1],
                      "bus": [[t+1, 0x3060+offset, capacity, int(i < 2)]]}
    return dict(resets=resets, budget=10, total=2,
                poll=[[1, 0, 45, 1, 0], [1, 0, 29, 2, 0],
                      [2, 1, 29, 2, 257], [3, 2, 29, 2, 256], [4, 3, 29, 2, 0],
                      [5, 1, 45, 1, 1], [6, 2, 45, 1, 1], [7, 3, 45, 1, 0]],
                dma=dict(window=[0x3060, 0x3644, 0x8040], live=[[0x3644, 16]],
                         slots=slots, runs=runs, shutdown=[40, 41, 42, 43, 50],
                         states=[[0, 0, 0, 0, 1, 0] for _ in range(3)], stop_limit=20))


class Capture(unittest.TestCase):
    def test_consistent_still_blocked(self):
        result = check(fixture())
        self.assertEqual(result["hardware"], "BLOCK")
        self.assertEqual(result["peak_us"], 6)
        self.assertEqual(result["irq29_45"]["cold"], ["changed"]*2)
        self.assertEqual(result["irq29_45"]["software"], ["same"]*2)

    def test_pending_requires_live_edge(self):
        trace = fixture()
        trace["poll"] = [
            [1, 0, 45, 1, 0], [2, 1, 45, 1, 257], [3, 2, 45, 1, 1], [4, 3, 45, 1, 0],
            [5, 0, 29, 2, 0], [6, 1, 29, 2, 256], [7, 2, 29, 2, 256], [8, 3, 29, 2, 0],
        ]
        with self.assertRaisesRegex(Block, "unwitnessed"):
            check(trace)
        trace["poll"][1][4] = 1
        self.assertEqual(check(trace)["peak_us"], 3)
        trace["poll"][5][4] = 257  # event already serviced
        with self.assertRaisesRegex(Block, "unwitnessed"):
            check(trace)

    def test_pending_after_ack_before_service(self):
        trace = fixture()
        trace["poll"].pop(5)
        trace["poll"].insert(4, [3, 1, 45, 1, 257])
        with self.assertRaisesRegex(Block, "unwitnessed"):
            check(trace)

    def test_simultaneous_pending(self):
        trace = fixture()
        # Both sources visible before either ACK. Finish RX first.
        trace["poll"].pop(5)
        trace["poll"].insert(3, [2, 1, 45, 1, 257])
        self.assertEqual(check(trace)["peak_us"], 6)

    def test_discrepancies(self):
        for path, value in [
            ("resets.software.rti.0", 0), ("resets.watchdog.entry.6", 1),
            ("resets.cold.attached.2", 0), ("resets.cold.mask.4", 2),
            ("total", 3), ("budget", 6), ("poll.2.4", 1), ("poll.3.4", 257),
            ("poll.4.3", 1), ("poll.1.2", 45), ("poll.6.0", 3),
            ("dma.live.0.0", 0x3643), ("dma.window.1", 0x3645),
            ("dma.slots.rx1.0", 408), ("dma.runs.rx0.bus", []),
            ("dma.runs.rx0.bus.0.0", 4), ("dma.runs.tx1.bus.0.3", 1),
            ("dma.runs.rx1.bus.0.1", 0), ("dma.runs.rx0.bus.0.2", 265),
            ("dma.runs.tx0.times.4", 0), ("dma.runs.rx0.times.5", 0),
            ("dma.runs.rx0.times.3", 5), ("dma.states.0.4", 0),
            ("dma.states.1.0", 1), ("dma.states.2.5", 1),
            ("dma.states.2.2", 1), ("dma.stop_limit", 10), ("budget", True),
        ]:
            trace = obj = fixture()
            *parents, key = [int(k) if k.isdigit() else k for k in path.split(".")]
            for parent in parents:
                obj = obj[parent]
            obj[key] = value
            with self.subTest(path=path), self.assertRaises(Block):
                check(trace)

    def test_ack_race_and_post_shutdown_write(self):
        trace = fixture()
        trace["poll"].insert(4, [3, 0, 29, 3, 0])
        trace["total"] = 3
        with self.assertRaisesRegex(Block, "coalesced"):
            check(trace)
        trace = fixture()
        trace["dma"]["runs"]["rx0"]["bus"].append([49, 0x31F8, 4, 1])
        with self.assertRaisesRegex(Block, "late"):
            check(trace)

    def test_missing(self):
        trace = fixture()
        for rows in (trace["poll"], trace["dma"]["states"], trace["resets"],
                     trace["resets"]["cold"], trace["dma"]["runs"]):
            key = next(iter(rows)) if isinstance(rows, dict) else len(rows)-1
            value = rows[key]
            del rows[key]
            with self.assertRaises(Block):
                check(trace)
            if isinstance(rows, dict):
                rows[key] = value
            else:
                rows.append(value)
        with self.assertRaises(Block):
            unique([("budget", 1)]*2)


if __name__ == "__main__":
    print(json.dumps(fixture(), indent=2))
