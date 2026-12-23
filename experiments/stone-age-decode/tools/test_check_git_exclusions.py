"""Tests for check_git_exclusions. Run from experiments/stone-age-decode:

    python3 -m unittest discover -s tools -p 'test_*.py'
"""
import unittest

from check_git_exclusions import forbidden


class ForbiddenPaths(unittest.TestCase):
    def test_game_audio_named_in_the_guide_is_refused(self):
        self.assertTrue(forbidden("handover/work_audio/GAME_AUDIO_t1_drum_layer_drums4.flac"))
        self.assertTrue(forbidden("handover/work_audio/GAME_AUDIO_t0_drum_layer_bars_1-20.flac"))

    def test_game_audio_is_refused_under_any_folder_or_extension(self):
        self.assertTrue(forbidden("docs/GAME_AUDIO_t1_drum_layer_drums4.bin"))
        self.assertTrue(forbidden("anything/drums4.wav"))
        self.assertTrue(forbidden("anything/t0_b2_drums.dat"))

    def test_only_exact_synth_bass_is_allowed(self):
        self.assertFalse(forbidden("handover/work_audio/synth_only_t1_fm1_bass_v3_5.flac"))
        for path in ("a.wav", "docs/x.mp3", "other.FLAC",
                     "handover/work_audio/other.flac", "synth_only_t1_fm1_bass_v3_5.flac", "x/y/z.ogg"):
            self.assertTrue(forbidden(path), path)

    def test_midi_and_voice_dumps_are_allowed(self):
        self.assertFalse(forbidden("handover/midi/t1_notes13.mid"))
        self.assertFalse(forbidden("handover/midi/delivered/sabgm_t1_fm1_bass_voice_plain.syx"))
        self.assertFalse(forbidden("handover/midi/delivered/song.mid"))

    def test_note_lists_are_allowed(self):
        for path in (
            "handover/notes/t1_notes_v3_5.json",
            "handover/settings/t0_v1_notes_full.json",
            "handover/settings/t0/notes_B.json",
            "handover/settings/t0/cand_B2.json",
            "handover/settings/t0/onsets_21_28_all.json",
            "handover/settings/t0/leadscan_5_12.json",
        ):
            self.assertFalse(forbidden(path), path)

    def test_pickle_and_scratch_are_refused(self):
        self.assertTrue(forbidden("handover/settings/basstgt.pkl"))
        self.assertTrue(forbidden("work/notes.json"))
        self.assertTrue(forbidden("scratch/work/out/v/v35.json"))

    def test_code_docs_and_settings_are_allowed(self):
        for path in (
            "README.md",
            "handover/HANDOVER.md",
            "handover/RESEARCH_LOG.md",
            "handover/restore_workdir.sh",
            "handover/scripts/sl.py",
            "handover/scripts/t1_v3_fit.json",
            "handover/settings/v35.json",
            "handover/settings/fmb_v35_plain.vced",
            "handover/settings/t0/P.json",
            "handover/work_audio/.gitignore",
            "handover/work_audio/README.txt",
        ):
            self.assertFalse(forbidden(path), path)


if __name__ == "__main__":
    unittest.main()
