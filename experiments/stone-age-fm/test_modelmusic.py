"""Offline checks for playing model-written MIDI."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

import engine
import modelmusic


def smf(notes, tempo=500000, division=480):
    """Build a one-track MIDI file from (tick, pitch, velocity, length) notes."""
    events = []
    for tick, pitch, velocity, length in notes:
        events += [(tick, 0x90, pitch, velocity), (tick + length, 0x80, pitch, 0)]
    track = bytearray(b"\x00\xff\x51\x03" + tempo.to_bytes(3, "big"))
    last = 0
    for tick, status, pitch, velocity in sorted(events, key=lambda e: (e[0], e[1] == 0x90)):
        delta, last = tick - last, tick
        varint = [delta & 0x7F]
        while delta >> 7:
            delta >>= 7
            varint.insert(0, delta & 0x7F | 0x80)
        track += bytes(varint) + bytes((status, pitch, velocity))
    track += b"\x00\xff\x2f\x00"
    return (b"MThd" + (6).to_bytes(4, "big") + b"\x00\x00\x00\x01" + division.to_bytes(2, "big")
            + b"MTrk" + len(track).to_bytes(4, "big") + bytes(track))


class ModelMusicTests(unittest.TestCase):
    def test_read_notes_follows_tempo(self):
        data = smf([(0, 60, 80, 480), (480, 64, 90, 480)], tempo=600000)
        self.assertEqual(modelmusic.read_notes(data), [(0, 600, 60, 80), (600, 1200, 64, 90)])

    def test_polyphony_limit(self):
        chord = [(0, 1000, p, 80) for p in (48, 52, 55, 59)]
        self.assertEqual(len(modelmusic.fit(chord)), modelmusic.POLYPHONY)

    def test_score_loops_and_stays_playable(self):
        data = smf([(0, 60, 80, 480), (480, 64, 70, 480), (960, 67, 70, 480)])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "a.mid")
            path.write_bytes(data)
            events = modelmusic.score(10000, random.Random(1), path)
        self.assertEqual(events[0][1], (0xC0, 0))
        active, attacks = set(), 0
        for t, message in events:
            self.assertLessEqual(t, 10000)
            if message[0] == 0x90:
                self.assertNotIn(message[1], active)
                active.add(message[1])
                attacks += 1
            elif message[0] == 0x80:
                active.remove(message[1])
        self.assertFalse(active)
        self.assertGreater(attacks, 3)  # the three-note phrase repeats

    def test_cli_dry_run(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "a.mid")
            path.write_bytes(smf([(0, 60, 80, 480)]))
            output = StringIO()
            argv = ["engine.py", "--style", "model", "--midi", str(path), "--dry-run", "--secs", "5"]
            with patch("sys.argv", argv), patch("engine.signal"), redirect_stdout(output):
                engine.main()
            self.assertIn("90 3C 50", output.getvalue())
            with patch("sys.argv", ["engine.py", "--style", "model", "--dry-run"]), \
                    redirect_stdout(StringIO()), patch("sys.stderr", StringIO()), self.assertRaises(SystemExit):
                engine.main()


if __name__ == "__main__":
    unittest.main()
