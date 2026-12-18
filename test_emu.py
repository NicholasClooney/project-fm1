"""Accuracy checks for the msfa based DX7 renderer: pitch, level steps, envelope
shape, a factory patch (E.PIANO 1, ROM1A) and mixing. All offline."""
import unittest

import numpy as np

import emu

SR = 44100

# ROM1A E.PIANO 1 in the 128 byte packed DX7 bulk format (as shipped with msfa).
EPIANO_PACKED = bytes((
    95, 29, 20, 50, 99, 95, 0, 0, 41, 0, 19, 0, 115, 24, 79, 2, 0,
    95, 20, 20, 50, 99, 95, 0, 0, 0, 0, 0, 0, 3, 0, 99, 2, 0,
    95, 29, 20, 50, 99, 95, 0, 0, 0, 0, 0, 0, 59, 24, 89, 2, 0,
    95, 20, 20, 50, 99, 95, 0, 0, 0, 0, 0, 0, 59, 8, 99, 2, 0,
    95, 50, 35, 78, 99, 75, 0, 0, 0, 0, 0, 0, 59, 28, 58, 28, 0,
    96, 25, 25, 67, 99, 75, 0, 0, 0, 0, 0, 0, 83, 8, 99, 2, 0,
    94, 67, 95, 60, 50, 50, 50, 50, 4, 6, 34, 33, 0, 0, 56, 24,
    69, 46, 80, 73, 65, 78, 79, 32, 49, 32))


def unpack(bulk):
    """DX7 packed voice (128 bytes) to VCED (155 bytes)."""
    v = bytearray(155)
    for op in range(6):
        b = bulk[op * 17:op * 17 + 17]
        o = op * 21
        v[o:o + 11] = b[:11]
        v[o + 11], v[o + 12] = b[11] & 3, (b[11] >> 2) & 3
        v[o + 13], v[o + 20] = b[12] & 7, b[12] >> 3
        v[o + 14], v[o + 15] = b[13] & 3, b[13] >> 2
        v[o + 16] = b[14]
        v[o + 17], v[o + 18] = b[15] & 1, b[15] >> 1
        v[o + 19] = b[16]
    v[126:135] = bulk[102:111]
    v[135], v[136] = bulk[111] & 7, bulk[111] >> 3
    v[137:141] = bulk[112:116]
    v[141], v[142], v[143] = bulk[116] & 1, (bulk[116] >> 1) & 7, bulk[116] >> 4
    v[144:155] = bulk[117:128]
    return bytes(v)


def sine_voice(level=99, coarse=1, rates=(99, 99, 99, 50), levels=(99, 99, 99, 0)):
    """Operator 1 alone on algorithm 32 (all carriers), the others silent."""
    v = bytearray(155)
    for op in range(6):
        o = op * 21
        v[o:o + 4] = bytes(rates)
        v[o + 4:o + 8] = bytes(levels)
        v[o + 16] = level if op == 5 else 0   # operator 1 is the last block
        v[o + 18] = coarse
        v[o + 20] = 7
    v[126:134] = bytes((99, 99, 99, 99, 50, 50, 50, 50))
    v[134] = 31
    v[144] = 24
    return bytes(v)


def part(voice, events, channel=0):
    return dict(voice=voice, channel=channel, events=events)


def hold(voice, note=60, velocity=100, seconds=1.0, off=None):
    events = [(0.0, "on", note, velocity)]
    if off is not None:
        events.append((off, "off", note, 0))
    return emu.render([part(voice, events)], seconds, SR)[:, 0]


def peak_freq(signal, lo=0, hi=SR / 2):
    window = signal * np.hanning(len(signal))
    spectrum = np.abs(np.fft.rfft(window, n=len(signal) * 8))
    freqs = np.fft.rfftfreq(len(signal) * 8, 1 / SR)
    spectrum[(freqs < lo) | (freqs > hi)] = 0
    return freqs[spectrum.argmax()]


def rms(signal):
    return float(np.sqrt(np.mean(np.square(signal))))


def db(a, b):
    return 20 * np.log10(a / b)


class EmuTests(unittest.TestCase):
    def test_load_voice(self):
        raw = unpack(EPIANO_PACKED)
        self.assertEqual(emu.load_voice(raw), raw)
        self.assertEqual(bytes(raw[145:155]), b"E.PIANO 1 ")
        dump = bytes((0xF0, 0x43, 0, 0, 1, 0x1B)) + raw + bytes(((-sum(raw)) & 0x7F, 0xF7))
        self.assertEqual(emu.load_voice(dump), raw)
        with self.assertRaises(ValueError):
            emu.load_voice(raw[:100])

    def test_pitch_follows_equal_temperament(self):
        voice = sine_voice()
        for note in (33, 45, 57, 69, 81, 93):
            hz = 440 * 2 ** ((note - 69) / 12)
            got = peak_freq(hold(voice, note)[SR // 4:], hz / 2, hz * 2)
            self.assertAlmostEqual(got, hz, delta=hz * 0.003 + 0.2, msg=note)

    def test_coarse_ratio(self):
        got = peak_freq(hold(sine_voice(coarse=3), 57)[SR // 4:])
        self.assertAlmostEqual(got, 660, delta=1.5)

    def test_output_level_steps_are_three_quarters_db(self):
        # DX7 output level: 0.75 dB per step (doubling every 8).
        loud = rms(hold(sine_voice(level=99))[SR // 4:])
        for level, steps in ((91, 8), (75, 24), (59, 40)):
            quiet = rms(hold(sine_voice(level=level))[SR // 4:])
            self.assertAlmostEqual(db(loud, quiet), 0.75 * steps, delta=0.6, msg=level)

    def test_envelope_attack_decay_release(self):
        # Level 99 peak, decay to level 80, hold, then release after key up.
        voice = sine_voice(rates=(60, 55, 99, 60), levels=(99, 80, 80, 0))
        audio = hold(voice, seconds=4, off=2.0)
        frame = lambda t: rms(audio[int(t * SR):int((t + 0.05) * SR)])
        peak = max(frame(t / 100) for t in range(0, 30))
        self.assertLess(frame(0.0), peak)                  # attack ramps up
        self.assertLess(frame(1.0), peak * 0.3)            # decayed after the peak
        self.assertAlmostEqual(frame(1.0), frame(1.9), delta=frame(1.0) * 0.05)
        # 19 output steps of 0.75 dB between the peak and the plateau.
        self.assertAlmostEqual(db(peak, frame(1.0)), 19 * 0.75, delta=3)
        self.assertLess(frame(2.3), frame(1.9) * 0.1)      # released at key up
        self.assertLess(frame(3.9), 1e-3)                  # silent at the end

    def test_velocity_scales_level(self):
        voice = sine_voice()
        voice = bytearray(voice)
        voice[5 * 21 + 15] = 7  # operator 1 key velocity sensitivity
        soft = rms(hold(bytes(voice), velocity=30)[SR // 4:])
        hard = rms(hold(bytes(voice), velocity=120)[SR // 4:])
        self.assertGreater(db(hard, soft), 6)

    def test_epiano1_factory_patch(self):
        voice = unpack(EPIANO_PACKED)
        audio = hold(voice, note=60, velocity=100, seconds=3, off=2.0)
        # Alg 5: carriers play the played pitch (C4 = 261.63 Hz).
        self.assertAlmostEqual(peak_freq(audio[int(0.1 * SR):int(1.1 * SR)], 100, 600),
                               261.63, delta=1.5)
        frame = lambda t: rms(audio[int(t * SR):int((t + 0.1) * SR)])
        self.assertLess(frame(1.5), frame(0.1))      # plucked: decays under the hold
        self.assertLess(frame(2.9), frame(1.9) * 0.2)  # damped after key up
        # Velocity brightens an electric piano (more energy above 1 kHz).
        def bright(velocity):
            x = hold(voice, 60, velocity, 1.0)[:SR // 2]
            s = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
            f = np.fft.rfftfreq(len(x), 1 / SR)
            return s[f > 1000].sum() / s.sum()
        self.assertGreater(bright(120), bright(40) * 1.5)

    def test_organ_edits_voice(self):
        import organ
        voice = emu.voice_from_edits(organ.organ_edits())
        self.assertEqual(voice[145:155], b"DEEP ORGAN")
        audio = hold(voice, note=60, seconds=2)[SR // 2:]
        spectrum = np.abs(np.fft.rfft(audio * np.hanning(len(audio))))
        freqs = np.fft.rfftfreq(len(audio), 1 / SR)
        level = lambda hz: spectrum[(abs(freqs - hz) < 3)].max()
        floor = np.median(spectrum)
        # Drawbars at 1/2, 1, 2, 3 and 4 times the played pitch, sustained.
        for ratio in (0.5, 1, 2, 3, 4):
            self.assertGreater(level(261.63 * ratio), floor * 50, msg=ratio)

    def test_parts_mix_independently(self):
        a = unpack(EPIANO_PACKED)
        b = sine_voice()
        ea = [(0.0, "on", 60, 90), (0.5, "off", 60, 0)]
        eb = [(0.2, "on", 64, 90), (0.9, "off", 64, 0)]
        both = emu.render([part(a, ea), part(b, eb, 1)], 1.5, SR)
        one = emu.render([part(a, ea)], 1.5, SR)
        two = emu.render([part(b, eb, 1)], 1.5, SR)
        self.assertEqual(both.shape, (int(1.5 * SR), 2))
        self.assertEqual(both.dtype, np.float32)
        np.testing.assert_allclose(both, one + two, atol=1e-6)
        np.testing.assert_array_equal(both[:, 0], both[:, 1])

    def test_write_wav_round_trip(self):
        import tempfile
        import wave
        audio = hold(sine_voice(), seconds=0.5)
        stereo = np.stack([audio, audio], axis=1)
        with tempfile.TemporaryDirectory() as folder:
            emu.write_wav(stereo, folder + "/a.wav")
            with wave.open(folder + "/a.wav") as f:
                self.assertEqual((f.getnchannels(), f.getframerate(), f.getnframes()),
                                 (2, SR, len(audio)))

    def test_render_midi_and_events(self):
        import mido
        import tempfile
        mid = mido.MidiFile(ticks_per_beat=480)
        track = mido.MidiTrack()
        mid.tracks.append(track)
        track.append(mido.MetaMessage("set_tempo", tempo=500000))  # 120 bpm
        track.append(mido.Message("note_on", channel=0, note=57, velocity=90, time=0))
        track.append(mido.Message("note_on", channel=2, note=69, velocity=90, time=480))
        track.append(mido.Message("note_on", channel=0, note=57, velocity=0, time=480))
        track.append(mido.Message("note_off", channel=2, note=69, time=480))
        voices = {0: sine_voice(), 2: unpack(EPIANO_PACKED)}
        with tempfile.TemporaryDirectory() as folder:
            mid.save(folder + "/t.mid")
            events = emu.midi_events(folder + "/t.mid")
            audio = emu.render_midi(folder + "/t.mid", voices)
        self.assertEqual([(round(e[0], 3), e[1], e[2]) for e in events],
                         [(0, 0, "on"), (0.5, 2, "on"), (1.0, 0, "off"), (1.5, 2, "off")])
        self.assertEqual(len(audio), int(3.5 * SR))  # last event + 2 s tail
        direct = emu.render_events(events, voices)
        np.testing.assert_array_equal(audio, direct)
        expected = emu.render([part(voices[0], [(0, "on", 57, 90), (1.0, "off", 57, 0)]),
                               part(voices[2], [(0.5, "on", 69, 90), (1.5, "off", 69, 0)], 2)],
                              3.5, SR)
        np.testing.assert_allclose(audio, expected, atol=1e-5)
        # A channel without a voice is skipped, or uses the default.
        only = emu.render_events(events, {0: voices[0]}, seconds=2)
        self.assertEqual(only.shape, (2 * SR, 2))
        dflt = emu.render_events(events, {0: voices[0]}, seconds=2, default=voices[2])
        self.assertGreater(np.abs(dflt - only).max(), 0.01)

    def test_chord_has_polyphony(self):
        events = [(0.0, "on", n, 90) for n in (48, 55, 60, 64)]
        audio = emu.render([part(sine_voice(), events)], 1.0, SR)[:, 0]
        for n in (48, 55, 60, 64):
            hz = 440 * 2 ** ((n - 69) / 12)
            spectrum = np.abs(np.fft.rfft(audio[SR // 4:] * np.hanning(SR * 3 // 4)))
            freqs = np.fft.rfftfreq(SR * 3 // 4, 1 / SR)
            self.assertGreater(spectrum[abs(freqs - hz) < 3].max(), np.median(spectrum) * 100)


if __name__ == "__main__":
    unittest.main()
