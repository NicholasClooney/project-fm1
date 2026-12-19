"""The organ's voice edits render as a drawbar organ through the emulator."""
import unittest

import numpy as np

import emu
import organ

SR = 44100


def hold(voice, note=60, seconds=1.0):
    part = dict(voice=voice, channel=0, events=[(0.0, "on", note, 100)])
    return emu.render([part], seconds, SR)[:, 0]


class OrganVoiceTest(unittest.TestCase):
    def test_organ_edits_voice(self):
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


if __name__ == "__main__":
    unittest.main()
