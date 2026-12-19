"""Offline checks for the four-voice EVE arrangement."""
from contextlib import redirect_stdout
from io import StringIO
import random
import unittest
from unittest.mock import Mock, patch

import engine
import eve
import organ


class EveTests(unittest.TestCase):
    def test_voices(self):
        for seed in range(12):
            events = eve.score(120000, random.Random(seed), [])
            active = set()
            velocities = []
            for t, message in events:
                self.assertLessEqual(t, 120000)
                if message[0] == 0x90:
                    _, pitch, velocity = message
                    self.assertTrue(32 <= pitch <= 60)
                    self.assertNotIn(pitch, active)
                    for other in active:
                        self.assertNotIn((pitch - other) % 12, (1, 6, 11))
                    active.add(pitch)
                    self.assertLessEqual(len(active), 4)
                    velocities.append(velocity)
                elif message[0] == 0x80:
                    active.remove(message[1])
            self.assertFalse(active)
            self.assertTrue(.4 <= len(velocities) / 120 <= .8)
            self.assertGreaterEqual(max(velocities) - min(velocities), 15)

    def test_program_before_fx_or_keep_ram(self):
        fx = [(2, 32)]
        events = eve.score(1000, random.Random(1), fx, 17)
        self.assertEqual(events[:2], [(0, (0xC0, 17)), (0, (0xB1, 2, 32))])
        self.assertEqual(events[1:], eve.score(1000, random.Random(1), fx, None))

    def test_cli_program_choices(self):
        def render(*args):
            output = StringIO()
            argv = ["engine.py", "--style", "eve", "--dry-run", "--secs", "10", "--seed", "14", *args]
            with patch("sys.argv", argv), patch("engine.signal"), redirect_stdout(output):
                engine.main()
            return [bytes.fromhex(line.split("s  ")[1]) for line in output.getvalue().splitlines()]

        default = render()
        current = render("--eve-program", "current")
        self.assertEqual(default[:2], [bytes((192, 1)), bytes((192, 0))])
        self.assertEqual(default[2:157], list(organ.organ_edits(random.Random(14).randrange(3))))
        self.assertEqual(default[157:], current)
        self.assertEqual(render("--eve-program", "0"), [bytes((192, 0)), *current])
        self.assertEqual(current[:len(engine.FX)], [bytes((177, *cc)) for cc in engine.FX])
        self.assertTrue(all(msg[0] in (128, 144) for msg in current[len(engine.FX):-6]))
        self.assertEqual(current[-6:], list(map(bytes, engine.RESET)))

    def test_variants_share_the_write_layout(self):
        base = list(organ.organ_edits(0))
        self.assertEqual(len(base), 155)
        for variant in (1, 2):
            edits = list(organ.organ_edits(variant))
            self.assertEqual(len(edits), 155)
            self.assertEqual([m[3:5] for m in edits], [m[3:5] for m in base])
            self.assertNotEqual(edits, base)

    def test_slow_load_and_interrupt(self):
        for interrupt in (False, True):
            now = 0
            sent = []

            def advance(seconds):
                nonlocal now
                now += seconds

            def send(message):
                sent.append((now, tuple(message)))
                if message[0] == 0xF0:
                    advance(.01)
                    if interrupt:
                        raise KeyboardInterrupt

            port = Mock(send_message=send)
            events = eve.score(2000, random.Random(1), engine.FX)
            with patch("engine.time", monotonic=lambda: now, sleep=advance), patch("engine.signal"):
                engine.play(events, 2000, port, StringIO(), setup=organ.load(engine.GAP))
            for (a, _), (b, _) in zip(sent, sent[1:]):
                self.assertGreaterEqual(b - a, .035 - 1e-9)
            self.assertEqual([msg for _, msg in sent[-6:]], engine.RESET)
            if interrupt:
                self.assertEqual(len(sent), 3 + len(engine.RESET))
            else:
                self.assertGreaterEqual(sent[157][0] - sent[156][0], 1)
                self.assertGreaterEqual(sent[-6][0] - sent[157][0], 2 - 1e-9)
