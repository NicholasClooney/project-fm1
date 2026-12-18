"""Offline checks for the FM1 organ and carrier probes."""
from io import StringIO
import unittest
from unittest.mock import Mock, patch

from engine import play

from tools.fm1_organ import audition, probe


class OrganTests(unittest.TestCase):
    def test_voice_ready_before_first_note(self):
        events, end = audition()
        self.assertEqual([tuple(msg) for _, msg in events[:2]], [(192, 1), (192, 0)])
        params = {}
        limits = [99] * 11 + [3, 3, 7, 3, 7, 99, 1, 31, 99, 14]
        globals_ = {134: 31, 135: 0, 139: 0, 140: 0, 144: 24}
        globals_.update(dict.fromkeys(range(130, 134), 50))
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
                self.assertEqual(message[5], globals_[address])
        self.assertEqual(params.keys(), set(range(126)) | globals_.keys())
        self.assertEqual([params[i] for i in range(18, 126, 21)], [0, 1, 1, 2, 3, 4])
        self.assertLess(events[-1][0], end)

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
        self.assertIn([0x80, 38, 0], messages)
        self.assertEqual([msg for msg in messages if msg[0] == 0xC0],
                         [[192, 1], [192, 0], [192, 1], [192, 0]])
