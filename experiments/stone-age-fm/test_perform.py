"""Perform a small three channel MIDI file offline: parsing, layer voices, WAV."""
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

import emu
import perform
import voices


def vlq(n):
    out = [n & 0x7F]
    while n >> 7:
        n >>= 7
        out.append(n & 0x7F | 0x80)
    return bytes(reversed(out))


def track(name, channel, notes, tempo=None):
    body = b"\x00\xff\x03" + bytes([len(name)]) + name.encode()
    if tempo:
        body += b"\x00\xff\x51\x03" + tempo.to_bytes(3, "big")
    tick = 0
    for start, length, pitch in notes:
        body += vlq(start - tick) + bytes([0x90 | channel, pitch, 90])
        body += vlq(length) + bytes([0x80 | channel, pitch, 0])
        tick = start + length
    body += b"\x00\xff\x2f\x00"
    return b"MTrk" + len(body).to_bytes(4, "big") + body


def song(names=("bass", "pad", "lead")):
    tracks = [track(names[0], 0, [(0, 480, 36), (480, 480, 43)], tempo=500000),
              track(names[1], 1, [(0, 960, 60)]),
              track(names[2], 2, [(0, 240, 72), (240, 240, 76), (480, 480, 79)])]
    return b"MThd" + (6).to_bytes(4, "big") + (1).to_bytes(2, "big") + len(tracks).to_bytes(2, "big") \
        + (480).to_bytes(2, "big") + b"".join(tracks)


class PerformTest(unittest.TestCase):
    def test_parse_times_and_names(self):
        events, names = perform.parse(song())
        self.assertEqual(names, {0: "bass", 1: "pad", 2: "lead"})
        offs = [ms for ms, m in events if m[0] == 0x82 and m[1] == 79]
        self.assertEqual(offs, [1000.0])  # 960 ticks at 120 bpm

    def test_assign_by_name_and_register(self):
        events, names = perform.parse(song())
        self.assertEqual(perform.assign(events, names), {0: "bass", 1: "pad", 2: "lead"})
        self.assertEqual(perform.assign(events, {}), {0: "bass", 1: "pad", 2: "lead"})
        self.assertEqual(perform.assign(events, names, {1: "deep-organ"})[1], "deep-organ")

    def test_composer_layer_names(self):
        events, names = perform.parse(song(("lead", "accompaniment", "bass")))
        self.assertEqual(perform.assign(events, names), {0: "lead", 1: "pad", 2: "bass"})

    def test_drums_skipped(self):
        events = [(0, (0x99, 36, 100)), (100, (0x89, 36, 0)), (0, (0x90, 60, 90)), (500, (0x80, 60, 0))]
        self.assertEqual(list(perform.assign(events, {})), [0])

    def test_render_has_all_layers(self):
        events, names = perform.parse(song())
        layers = perform.assign(events, names)
        audio = perform.perform(events, layers, emu, voices.load, tail=1.0)
        self.assertEqual(audio.shape[1], 2)
        self.assertEqual(len(audio), 44100 * 2)
        self.assertLessEqual(float(abs(audio).max()), 1.0)
        solo = perform.perform(events, {0: "bass"}, emu, voices.load, tail=1.0)
        n = min(len(audio), len(solo))
        self.assertFalse(np.allclose(audio[:n], solo[:n]))
        self.assertGreater(float(abs(audio).max()), 0.01)

    def test_cli_writes_wav(self):
        with tempfile.TemporaryDirectory() as folder:
            mid, wav = Path(folder, "a.mid"), Path(folder, "a.wav")
            mid.write_bytes(song())
            perform.main([str(mid), str(wav), "--tail", "0.5"])
            with wave.open(str(wav)) as f:
                self.assertEqual((f.getnchannels(), f.getframerate()), (2, 44100))

    def test_lead_only_for_hardware(self):
        events, names = perform.parse(song())
        lead = perform.lead_only(events, perform.assign(events, names))
        self.assertEqual({m[0] & 0x0F for _, m in lead}, {0})
        self.assertEqual({m[1] for _, m in lead}, {72, 76, 79})


if __name__ == "__main__":
    unittest.main()


class SceneTest(unittest.TestCase):
    def test_voice_files_are_155_bytes_and_differ_by_role(self):
        import scene_voices
        files = scene_voices.files()
        self.assertIn("town-percussion", files)
        for stem, (_, data) in files.items():
            self.assertEqual(len(data), 155, stem)
            self.assertLess(max(data), 128, stem)
        self.assertNotEqual(files["town-lead"][1], files["town-bass"][1])

    def test_committed_voices_match_generator(self):
        import scene_voices
        for stem, (_, data) in scene_voices.files().items():
            self.assertEqual(voices.load(stem), data, f"run python scene_voices.py ({stem})")

    def test_scene_render_is_audible_and_unclipped(self):
        with tempfile.TemporaryDirectory() as folder:
            wav = Path(folder, "t.wav")
            perform.main(["--scene", "battle", "--seed", "1", str(wav)])
            with wave.open(str(wav)) as f:
                pcm = np.frombuffer(f.readframes(f.getnframes()), "<i2") / 32768
        self.assertGreater(float(np.sqrt((pcm ** 2).mean())), 0.01)
        self.assertLess(float((abs(pcm) >= 0.999).mean()), 0.001)

    def test_scene_assign_maps_roles_and_drums(self):
        events, names = perform.parse(song(("lead", "accompaniment", "bass")))
        chosen = perform.scene_assign(events, names, "town", lambda n: True)
        self.assertEqual(chosen, {0: "town-lead", 1: "town-accompaniment", 2: "town-bass"})
