"""Run from the experiment with python3 -B -m unittest discover -s ble-boot/m53-boot/radio."""

from dataclasses import replace
import unittest

from model import Block, Event, START, STOP, check, layout, vector_write


RAM = {"boot": (0x2000, 0x6000), "rx0": (0x8000, 64), "tx0": (0x8040, 64)}
RX = ("submit rx0", "complete rx0", "rx_irq rx0", "return rx0")
TX = ("submit tx0", "complete tx0", "event_irq tx0", "return tx0")


def trace(ops):
    now = 0
    for command in ops:
        op, _, slot = command.partition(" ")
        yield Event(now, op, slot, 64 if op == "submit" else 0)
        now += {"g2": 28, "g3": 62, "g8_write": 37, "g8_next": 30}.get(op, 1)


GOOD = list(trace(START + RX + TX + STOP))


class Reservations(unittest.TestCase):
    def test_fences(self):
        layout({"exact": (0x2000, 29696)})
        for start, size in [(0x1FFF, 2), (0x2000, 29697), (0x2000, 0),
                            (0x9000, 0xFFFFFFFF), (0xA7FF, 2), (0xA830, 0x5E4),
                            (0x167FF, 2)] + [(i, 1) for i in (
                                0, 0x9400, 0x9800, 0xA800, 0x16800, 0x20000,
                                0x28000, 0x30000, 0x7F000, 0x7FD80, 0x80000)]:
            with self.assertRaises(Block):
                layout({"bad": (start, size)})

    def test_vectors(self):
        for i, n in [(29, 1), (45, 1), (0, 128)]:
            with self.assertRaisesRegex(Block, "reserved"):
                vector_write(i, n)
        for op in ("enable29", "enable45", "poll", "claim_timer"):
            self.reject_event(op)

    def reject_event(self, op):
        with self.assertRaises(Block):
            check(RAM, trace(START + (op,) + STOP))

    def test_extents(self):
        for region in [(0x7FFC, 64), (0x8101, 64), (0x8000, 63), (0x8004, 64)]:
            with self.assertRaises(Block):
                check(dict(RAM, rx0=region), GOOD)
        for length in [0, -1, 65]:
            i = len(START)
            with self.assertRaises(Block):
                check(RAM, GOOD[:i] + [replace(GOOD[i], length=length)] + GOOD[i+1:])


class Session(unittest.TestCase):
    def test_reuse_and_drain(self):
        self.assertEqual(check(RAM, GOOD), "MODEL ONLY")
        check(RAM, trace(START + RX + RX + TX + TX + STOP))
        check(RAM, trace(START + ("submit tx0",) + STOP[:3] +
                         ("complete tx0", "masked_drain tx0") + STOP[3:]))

    def test_interruptions(self):
        for i in range(len(GOOD) + 1):
            with self.assertRaisesRegex(Block, "reset"):
                check(RAM, GOOD[:i] + [Event(0, "reset")] + GOOD[i:])
            if i < len(GOOD):
                with self.assertRaises(Block):
                    check(RAM, GOOD[:i] + GOOD[i+1:])

    def test_order(self):
        for path in (RX, TX):
            for i in range(1, 4):
                with self.assertRaisesRegex(Block, "early reuse"):
                    check(RAM, trace(START + path[:i] + path + STOP))
        for body in (RX[:1], TX[:2], RX[:3], RX[:2] + TX[2:],
                     RX[:2] + TX[:2] + RX[2:3] + TX[2:] + RX[3:],
                     STOP[:1] + TX + STOP[1:],
                     TX[:1] + STOP[:3] + TX[1:] + STOP[3:]):
            with self.assertRaises(Block):
                check(RAM, trace(START + body + (() if "sync" in body else STOP)))

    def test_waits_and_timeouts(self):
        for i, event in enumerate(GOOD):
            if event.op in ("g2", "g3", "g8_write", "g8_next"):
                with self.assertRaisesRegex(Block, "short wait"):
                    check(RAM, GOOD[:i+1] + [replace(e, tick=e.tick-1) for e in GOOD[i+1:]])
            if event.op in ("pll_lock", "vco_done", "trim_done"):
                with self.assertRaisesRegex(Block, "step timeout"):
                    check(RAM, GOOD[:i] + [replace(event, tick=event.tick+100)])

    def test_stalls_despite_intervening_events(self):
        for prefix, reason in [(RX[:1], "stuck DMA"), (TX[:2], "IRQ timeout"),
                               (STOP[:1], "shutdown timeout")]:
            events = list(trace(START + prefix))
            events.extend([Event(events[-1].tick + t, "feed") for t in range(100, 601, 100)])
            with self.assertRaisesRegex(Block, reason):
                check(RAM, events)
        with self.assertRaisesRegex(Block, "watchdog expired"):
            check(RAM, trace(START + RX * 100 + STOP))
