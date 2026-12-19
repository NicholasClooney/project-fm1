"""Tests for midi_io tempo default, read_wav_mono scaling, cache VERSION and build_round3.to_ticks."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cleanup_notes as cn  # noqa: E402
import crosscheck as cc  # noqa: E402
import midi_io  # noqa: E402


def vlq(n):
    out = [n & 127]
    n >>= 7
    while n:
        out.append(128 | (n & 127))
        n >>= 7
    return bytes(reversed(out))


def midi_file(path, tempo_us, ppq=480):
    ev = b"\x00\xff\x51\x03" + tempo_us.to_bytes(3, "big") if tempo_us else b""
    ev += vlq(480) + b"\x90\x3c\x64" + vlq(480) + b"\x80\x3c\x00" + b"\x00\xff\x2f\x00"
    Path(path).write_bytes(b"MThd" + struct.pack(">IHHH", 6, 0, 1, ppq) + b"MTrk" + struct.pack(">I", len(ev)) + ev)


class MidiTempo(unittest.TestCase):
    def test_tempo_at_tick_zero_replaces_the_default(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "a.mid"
            midi_file(f, 400000)
            n = midi_io.read_notes(f)[0][0]
            self.assertAlmostEqual(n["start_s"], 0.4)
            midi_file(f, 0)
            self.assertAlmostEqual(midi_io.read_notes(f)[0][0]["start_s"], 0.5)


class WavScale(unittest.TestCase):
    def test_int16_and_int32_scale_to_the_same_float(self):
        with tempfile.TemporaryDirectory() as d:
            for dt, full in ((np.int16, 32767), (np.int32, 2147483647)):
                f = Path(d) / f"{dt.__name__}.wav"
                wavfile.write(f, 8000, np.array([full // 2, -(full // 2)], dtype=dt))
                _, x = cc.read_wav_mono(f)
                self.assertAlmostEqual(x[0], 0.5, places=3)


class Version(unittest.TestCase):
    def test_version_changes_the_cache_key(self):
        with tempfile.TemporaryDirectory() as d:
            for sub, name in (("midi", "other.mid"), ("stems", "other.wav")):
                (Path(d) / sub).mkdir()
                (Path(d) / sub / name).write_bytes(b"x")
            a = cn.cache_key(Path(d), "other", cn.Params())
            old, cn.VERSION = cn.VERSION, cn.VERSION + 1
            try:
                self.assertNotEqual(a, cn.cache_key(Path(d), "other", cn.Params()))
            finally:
                cn.VERSION = old


class ToTicks(unittest.TestCase):
    def test_window_shift_and_filter(self):
        from candidates import build_round3 as r3
        from candidates import build as b
        w = cc.WIN_START
        notes = [dict(start_s=w + 1.0, dur_s=0.5, midi=60, vel=80), dict(start_s=w - 0.1, dur_s=0.5, midi=61, vel=80),
                 dict(start_s=w + cc.WIN_LEN + 0.1, dur_s=0.5, midi=62, vel=80)]
        out = r3.to_ticks(notes)
        self.assertEqual(out, [(round(b.TICKS_PER_SEC), 60, round(0.5 * b.TICKS_PER_SEC), 80)])


if __name__ == "__main__":
    unittest.main()
