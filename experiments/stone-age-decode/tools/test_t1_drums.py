"""Tests for the t1 drum tools with a stand-in simulator (no voice search, game audio or real MIDI needed).

    scratch/venv/bin/python -m unittest discover -s tools -p 'test_t1_drums*.py'
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t1_drums_hits as hits
import t1_drums_lib as lib
import t1_drums_noise as noise
import t1_drums_onsets as onsets
import t1_drums_render as rend
import t1_drums_trim as trim

OP = dict(ol=99, mode=0, coarse=1, fine=0, det=7, r1=99, r2=50, r3=50, r4=60, l1=99, l2=0, l3=0, l4=0)
PARAMS = dict(alg=5, fb=0, note=60, shift=0, peg_r1=99, peg_r2=99, peg_l1=50, peg_l4=50, ops=[OP] * 6)


class FakeEmu:
    """Plays a 1 kHz tone while the key is held, louder with velocity, and records each call."""

    def __init__(self):
        self.calls = []

    def render(self, parts, seconds):
        events = parts[0]["events"]
        self.calls.append((parts[0]["voice"], events, seconds))
        n = int(round(seconds * lib.SR))
        velocity = events[0][3]
        held = int(round(events[1][0] * lib.SR)) if len(events) > 1 else n
        x = np.sin(2 * np.pi * 1000 * np.arange(n) / lib.SR) * velocity / 127
        x[held:] = 0
        return np.stack([x, x], 1).astype(np.float32)


def kit_in(folder, voices):
    """Write a kit of stand-in voices and return its path."""
    folder = Path(folder)
    (folder / "voices").mkdir()
    for v in voices:
        (folder / "voices" / f"{v['name']}.json").write_text(json.dumps(PARAMS))
        v.setdefault("file", f"voices/{v['name']}.json")
    path = folder / "kit.json"
    path.write_text(json.dumps(dict(voices=voices)))
    return path


class Grid(unittest.TestCase):
    def test_steps_follow_the_swing(self):
        self.assertEqual(lib.step_pos(0), 0)
        self.assertEqual(lib.step_pos(1), 7938)  # off-16th at 0.30 beat
        self.assertEqual(lib.step_pos(2), 13226)
        self.assertEqual(lib.hit_pos(2, 0), lib.BAR)
        self.assertEqual(lib.step_tick(1), 144)
        self.assertEqual(lib.step_tick(15), 7 * 240 + 144)


class Voice(unittest.TestCase):
    def test_voice_is_155_bytes_with_velocity_on_carriers_only(self):
        v = lib.voice_bytes(rend.voice_dict(PARAMS), name="TEST", kvs=4)
        self.assertEqual(len(v), 155)
        sensitivity = [v[k * 21 + 15] for k in range(6)]  # stored op6 first
        self.assertEqual(sensitivity, [0, 4, 0, 4, 0, 4])  # algorithm 5: carriers are 1, 3, 5
        self.assertEqual(v[134], 4)  # algorithm 5 is stored as 4

    def test_sysex_frame_and_checksum(self):
        v = lib.voice_bytes(rend.voice_dict(PARAMS))
        s = lib.syx(v)
        self.assertEqual(s[:6], bytes([0xF0, 0x43, 0, 0, 1, 0x1B]))
        self.assertEqual(s[-1], 0xF7)
        self.assertEqual((sum(v) + s[-2]) & 0x7F, 0)


class Distance(unittest.TestCase):
    def test_distance_is_blind_to_level(self):
        rng = np.random.default_rng(1)
        x = rng.standard_normal(8000) * np.exp(-np.arange(8000) / 1500)
        a = lib.melpow(x, 1024, 128)
        d, gain = lib.spectral_distance(a, lib.melpow(0.1 * x, 1024, 128))
        self.assertLess(d, 0.2)
        self.assertAlmostEqual(gain, 20, delta=1.6)

    def test_energy_outside_the_band_is_measured(self):
        t = np.arange(8820) / lib.SR
        low = np.sin(2 * np.pi * 200 * t)
        self.assertLess(lib.outside_db(low, 100, 400), 0.1)
        self.assertAlmostEqual(lib.outside_db(low + np.sin(2 * np.pi * 5000 * t), 100, 400), 3.0, delta=0.1)


    def test_peak_distance_sees_a_misplaced_partial(self):
        t = np.arange(8820) / lib.SR
        fine = lambda x: lib.melpow(x, 4096, 256, 240)
        target = fine(np.sin(2 * np.pi * 820 * t))
        self.assertLess(lib.peak_distance(target, fine(0.2 * np.sin(2 * np.pi * 820 * t))), 0.05)
        self.assertGreater(lib.peak_distance(target, fine(np.sin(2 * np.pi * 1910 * t))), 0.9)


class Notes(unittest.TestCase):
    def test_midi_round_trip_keeps_voice_time_and_velocity(self):
        with tempfile.TemporaryDirectory() as d:
            kit = rend.load_kit(kit_in(d, [dict(name="low", pan=0.0), dict(name="hat", pan=0.0)]))
            notes = [dict(voice="low", tick=0, ticks=240, velocity=100),
                     dict(voice="hat", tick=lib.step_tick(1), ticks=100, velocity=64),
                     dict(voice="hat", tick=1920 + lib.step_tick(2), ticks=100, velocity=30)]
            rend.write_notes(Path(d) / "d.mid", kit, notes)
            back = rend.read_notes(Path(d) / "d.mid")
        self.assertEqual([(n["voice"], n["velocity"]) for n in back], [("low", 100), ("hat", 64), ("hat", 30)])
        for n, start in zip(back, (0, lib.step_pos(1), lib.BAR + lib.step_pos(2))):
            self.assertAlmostEqual(n["start"], start, delta=3)  # 0.30 beat is 144 ticks, 2 samples early
        self.assertAlmostEqual(back[0]["gate"], 240 * lib.BAR / 1920 / lib.SR, places=4)

    def test_a_key_goes_up_before_the_same_voice_is_struck_again(self):
        with tempfile.TemporaryDirectory() as d:
            kit = rend.load_kit(kit_in(d, [dict(name="hat", pan=0.0)]))
            notes = [dict(voice="hat", tick=0, ticks=500, velocity=90), dict(voice="hat", tick=240, ticks=500, velocity=80)]
            rend.write_notes(Path(d) / "d.mid", kit, notes)
            back = rend.read_notes(Path(d) / "d.mid")
        self.assertEqual([n["velocity"] for n in back], [90, 80])
        self.assertAlmostEqual(back[0]["gate"], 240 * lib.BAR / 1920 / lib.SR, places=4)


class Layer(unittest.TestCase):
    def player(self, d, **voice):
        emu = FakeEmu()
        return rend.Player(emu, rend.load_kit(kit_in(d, [dict(name="hat", **voice)]))), emu

    def test_pan_gain_and_position(self):
        with tempfile.TemporaryDirectory() as d:
            player, emu = self.player(d, pan=0.5, gain_db=-6.0)
            out = player.layer([dict(voice="hat", start=1000, velocity=127, gate=0.1)], 20000)
        self.assertEqual(float(np.abs(out[:1000]).max()), 0.0)
        body = out[3000:5000]
        self.assertAlmostEqual(float(np.abs(body[:, 0]).max()), 1.5 * 10 ** (-6 / 20), delta=0.04)
        self.assertAlmostEqual(float(np.abs(body[:, 1]).max()), 0.5 * 10 ** (-6 / 20), delta=0.02)
        self.assertEqual(emu.calls[0][1][0][2:], (60, 127))  # the voice's own key, the note's velocity

    def test_equal_notes_are_played_once(self):
        with tempfile.TemporaryDirectory() as d:
            player, emu = self.player(d, pan=0.0)
            player.layer([dict(voice="hat", start=0, velocity=90, gate=0.1), dict(voice="hat", start=9000, velocity=90, gate=0.1)], 30000)
        self.assertEqual(len(emu.calls), 1)

    def test_nothing_passes_above_the_original_band(self):
        class Bright(FakeEmu):
            def render(self, parts, seconds):
                n = int(round(seconds * lib.SR))
                x = np.sin(2 * np.pi * 15000 * np.arange(n) / lib.SR)
                return np.stack([x, x], 1).astype(np.float32)

        with tempfile.TemporaryDirectory() as d:
            kit = rend.load_kit(kit_in(d, [dict(name="hat", pan=0.0)]))
            out = rend.Player(Bright(), kit).layer([dict(voice="hat", start=0, velocity=100, gate=0.1)], 20000)
        self.assertLess(float(np.abs(out[4000:]).max()), 0.02)


class Onsets(unittest.TestCase):
    def ping(self, freq, seconds=0.12):
        t = np.arange(int(seconds * lib.SR)) / lib.SR
        return np.sin(2 * np.pi * freq * t) * np.exp(-t / 0.03)

    def test_each_sound_is_found_on_its_own_steps_only(self):
        mono = np.zeros(2 * lib.BAR)
        plan = {300.0: [(1, 2), (1, 9), (2, 4)], 1500.0: [(1, 5), (2, 4), (2, 11)]}
        for freq, where in plan.items():
            for bar, step in where:
                at = lib.hit_pos(bar, step)
                mono[at:at + len(self.ping(freq))] += self.ping(freq)
        classes = [dict(name="a", lo=200, hi=450, hits=[dict(bar=1, step=2)]),
                   dict(name="b", lo=1000, hi=2200, hits=[dict(bar=1, step=5)])]
        share = onsets.shares(mono, [onsets.reference(c, mono) for c in classes], 1, 2)
        for k, where in enumerate(plan.values()):
            found = {(int(b) + 1, int(s)) for b, s in zip(*np.nonzero(share[:, :, k] >= 10 ** (-14 / 20)))}
            self.assertEqual(found, set(where))
        self.assertAlmostEqual(share[0, 2, 0], 1.0, delta=0.05)

    def test_a_sound_that_keeps_ringing_is_not_a_new_strike(self):
        t = np.arange(lib.BAR) / lib.SR
        mono = np.sin(2 * np.pi * 300 * t) * (t > lib.hit_pos(1, 2) / lib.SR)
        cls = dict(name="a", lo=200, hi=450, hits=[dict(bar=1, step=2)])
        share = onsets.shares(mono, [onsets.reference(cls, mono)], 1, 1)
        self.assertEqual(list(np.flatnonzero(share[0, :, 0] >= 0.2)), [2])


class Hits(unittest.TestCase):
    def test_strongest_pitch_of_a_hit(self):
        t = np.arange(8192) / lib.SR
        x = np.sin(2 * np.pi * 820 * t) + 0.3 * np.sin(2 * np.pi * 1900 * t)
        self.assertAlmostEqual(hits.main_peak(x, 300, 4000), 820, delta=12)


class Noise(unittest.TestCase):
    PARAMS = dict(type="noise", name="n", seed=3, shift=0, knots=[0.0, 0.01, 0.05],
                  bands=[dict(lo=4000, hi=5000, levels_db=[-90.0, 0.0, -20.0], decay_db_s=400),
                         dict(lo=8000, hi=9000, levels_db=[-90.0, -10.0, -40.0], decay_db_s=400)])

    def test_noise_stays_inside_its_bands_and_follows_its_curve(self):
        x = noise.note(self.PARAMS)
        spectrum = np.abs(np.fft.rfft(x)) ** 2
        freq = np.fft.rfftfreq(len(x), 1 / lib.SR)
        inside = ((freq >= 3900) & (freq <= 5100)) | ((freq >= 7900) & (freq <= 9100))
        self.assertLess(spectrum[~inside].sum() / spectrum.sum(), 1e-2)
        level = lambda t: 10 * np.log10((x[int(t * lib.SR):int(t * lib.SR) + 220] ** 2).mean() + 1e-20)
        self.assertAlmostEqual(level(0.008) - level(0.048), 18, delta=5)
        self.assertLess(level(0.3), level(0.008) - 80)
        self.assertAlmostEqual(20 * np.log10(np.abs(noise.note(self.PARAMS, -6.0)).max() / np.abs(x).max()), -6, delta=0.01)

    def test_a_measured_hit_gives_its_bands_and_decay(self):
        mono = 1e-4 * np.random.default_rng(1).standard_normal(2 * lib.BAR)
        hit = noise.note(self.PARAMS)
        at = lib.hit_pos(1, 4)
        mono[at:at + len(hit)] += hit
        cls = dict(name="n", lo=3500, hi=10800, hits=[dict(bar=1, step=4, len=0.17)])
        p = noise.measure(mono, cls)
        loud = max(p["bands"], key=lambda b: max(b["levels_db"]))
        self.assertTrue(loud["lo"] <= 4500 <= loud["hi"])
        self.assertEqual(max(loud["levels_db"]), 0.0)
        quiet = next(b for b in p["bands"] if b["lo"] <= 6500 <= b["hi"])
        self.assertLess(max(quiet["levels_db"]), -30)

    def test_the_layer_plays_a_noise_voice(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "n.noise.json").write_text(json.dumps(dict(self.PARAMS, note=96)))
            (Path(d) / "kit.json").write_text(json.dumps(dict(voices=[dict(name="n", file="n.noise.json", pan=0.0, gain_db=0.0)])))
            player = rend.Player(FakeEmu(), rend.load_kit(Path(d) / "kit.json"))
            layer = player.layer([dict(voice="n", start=1000, velocity=100, gate=0.1)], 20000)
            self.assertEqual(float(np.abs(layer[:990]).max()), 0.0)
            self.assertGreater(float(np.abs(layer[1000:3000]).max()), 0.0)


class Trim(unittest.TestCase):
    def test_levels_follow_the_energy_and_stay_inside_the_limit(self):
        rng = np.random.default_rng(2)
        a, b = rng.random((8, 40)), rng.random((8, 40))
        change = trim.trims(4.0 * a + 0.25 * b, [a, b], 9.0)
        self.assertAlmostEqual(change[0], 6.02, delta=0.05)
        self.assertAlmostEqual(change[1], -6.02, delta=0.05)
        self.assertEqual(list(trim.trims(1000.0 * a, [a], 9.0)), [9.0])


if __name__ == "__main__":
    unittest.main()
