import random
import unittest

import engine
import eve
import stoneage
import voices


class StubEmulator:
    def __init__(self):
        self.calls = []

    def render(self, parts, seconds, sr=44100):
        self.calls.append(("render", parts, seconds))
        return "audio"

    def play(self, audio, sr):
        self.calls.append(("play", audio, sr))

    def write_wav(self, audio, path):
        self.calls.append(("wav", audio, path))


class MacBackendTests(unittest.TestCase):
    def test_stoneage_splits_channels_and_plays(self):
        events = stoneage.score(20000, random.Random(3), "town", split=True)
        emu = StubEmulator()
        engine.mac_render(events, 20000, "stoneage", emu)
        render, play = emu.calls
        parts = render[1]
        self.assertEqual([p["channel"] for p in parts], [0, 1, 2])
        for part in parts:
            self.assertEqual(len(part["voice"]), 155)
            ons = [e for e in part["events"] if e[1] == "on"]
            offs = [e for e in part["events"] if e[1] == "off"]
            self.assertTrue(ons)
            self.assertEqual(len(ons), len(offs))
        self.assertEqual(play, ("play", "audio", 44100))

    def test_wav_and_single_part(self):
        events = engine.score(30000, random.Random(1))
        emu = StubEmulator()
        engine.mac_render(events, 30000, "space", emu, wav="out.wav")
        self.assertEqual([c[0] for c in emu.calls], ["render", "wav"])
        self.assertEqual(len(emu.calls[0][1]), 1)

    def test_unsplit_stoneage_unchanged(self):
        a = stoneage.score(20000, random.Random(3), "town")
        self.assertTrue(all(m[0] & 0x0F == 0 for _, m in a if m[0] & 0xF0 in (0x80, 0x90)))

    def test_voice_files_match_organ_loader(self):
        import organ
        for i, stem in enumerate(voices.ORGAN_FILES):
            self.assertEqual(voices.from_edits(organ.organ_edits(i)), voices.load(stem))
        for stem, data in voices.files().items():
            self.assertEqual(data, voices.load(stem))

    def test_eve_uses_seeded_organ_variant(self):
        import organ
        for seed in range(6):
            variant = engine.eve_variant(seed)
            events = eve.score(20000, random.Random(seed), engine.FX, None)
            part = engine.parts(events, "eve", variant=variant)[0]
            self.assertEqual(part["voice"], voices.from_edits(organ.organ_edits(variant)))

    def test_vced_loader_sends_all_155_params(self):
        import organ
        data = voices.load("bass")
        events = organ.load_vced(engine.GAP, data)
        self.assertEqual(len(events), 157)
        self.assertEqual(voices.from_edits(m for _, m in events[2:]), data)

    def test_voice_override(self):
        events = stoneage.score(20000, random.Random(3), "town", split=True)
        blob = bytes(155)
        self.assertTrue(all(p["voice"] == blob for p in engine.parts(events, "stoneage", voice=blob)))


if __name__ == "__main__":
    unittest.main()
