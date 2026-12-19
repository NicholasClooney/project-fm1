"""Offline checks for the FM1 organ and carrier probes."""
from io import StringIO
import unittest
from unittest.mock import Mock, patch

from engine import play

from tools.fm1_organ import after_load, audition, probe


class OrganTests(unittest.TestCase):
    def test_voice_ready_before_first_note(self):
        events, end = audition()
        self.assertEqual([tuple(msg) for _, msg in events[:2]], [(192, 1), (192, 0)])
        params = {}
        limits = [99] * 11 + [3, 3, 7, 3, 7, 99, 1, 31, 99, 14]
        globals_ = [99]*4 + [50]*4 + [31, 0, 1, 35, 0, 0, 0, 0, 0, 0, 24, *b"DEEP ORGAN"]
        for t, message in events[2:]:
            if message[0] == 0x90:
                break
            self.assertEqual(message[:3], bytes.fromhex("F0 43 10"))
            self.assertEqual(message[6:], b"\xf7")
            address = 128 * message[3] + message[4]
            params[address] = message[5]
            if address < 126:
                self.assertLessEqual(message[5], limits[address % 21])
            else:
                self.assertEqual(message[5], globals_[address - 126])
        self.assertEqual(list(params), list(range(155)))
        self.assertEqual(len(events), 2 + 155 + 8)
        self.assertEqual(events[157][0] - events[156][0], 1000)
        self.assertEqual([msg[1] for _, msg in events[157:161]], [48, 55, 60, 64])
        for (on, msg), (off, release) in zip(events[157:161], events[161:]):
            self.assertEqual(off - on, 3000)
            self.assertEqual(release, (0x80, msg[1], 0))
        self.assertEqual([params[i] for i in range(18, 126, 21)], [0, 1, 1, 2, 3, 4])
        self.assertLess(events[-1][0], end)

    def test_late_load_keeps_one_second_before_chord(self):
        events, _ = audition()
        times = iter([0, 6.3])
        shifted = list(after_load(events, lambda: next(times)))
        self.assertEqual(shifted[157][0], 7300)
        self.assertEqual(shifted[161][0], 10300)

    def test_only_one_output_at_each_probe_note(self):
        for pair, expected in (("a", [37, 58]), ("b", [79, 100])):
            levels, heard = {}, []
            for _, msg in probe(pair)[0]:
                if msg[0] == 0xF0:
                    levels[msg[4]] = msg[5]
                elif msg[0] == 0x90 and levels:
                    self.assertEqual(len(levels), 6)
                    heard.append({a: v for a, v in levels.items() if v})
            self.assertEqual(heard, [{a: 90} for a in expected])

    def test_hold_leaves_room_for_another_player(self):
        events, end = audition(hold=60)
        self.assertGreaterEqual(end - events[-1][0], 60000)
        self.assertTrue(all(msg[0] == 0xF0 for _, msg in events[2:]))

    def test_interrupt_releases_note_and_restores_program(self):
        now = 0
        sent = []

        def advance(seconds):
            nonlocal now
            now += seconds

        def send(message):
            sent.append((now, message))
            if message[0] == 0x90:
                raise KeyboardInterrupt

        port = Mock(send_message=send)
        with patch("engine.time", monotonic=lambda: now, sleep=advance), patch("engine.signal"):
            play(*audition(), port, StringIO())
        for (a, _), (b, _) in zip(sent, sent[1:]):
            self.assertGreaterEqual(b - a, 0.035 - 1e-9)
        messages = [msg for _, msg in sent]
        self.assertIn([0x80, 48, 0], messages)
        self.assertEqual([msg for msg in messages if msg[0] == 0xC0],
                         [[192, 1], [192, 0], [192, 1], [192, 0]])
