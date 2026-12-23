# What belongs in Git

Publish hand-written and transcribed notes. Keep the game's recordings local, including any mix that uses them.

| Path under `handover/` | Storage | Reason |
|---|---|---|
| `midi/*.mid` (7), `midi/delivered/*.mid` (10) | Git LFS | Render inputs and delivered MIDI |
| `midi/delivered/*.syx` (6), `settings/*.vced` (6) | Git LFS | Binary FM1 voices |
| `work_audio/synth_only_t1_fm1_bass_v3_5.flac` | Git LFS | Simulator output needed to restore t1 v3.5, no game audio |
| `notes/*.json` (4), `settings/t0_v1_notes_full.json` (1) | Git | Review notes and t0 fragments |
| `settings/t0/{cand,leadscan,onsets,notes}_*.json` (12) | Git | Candidates, detections and fitted notes |
| `work_audio/GAME_AUDIO_t1_drum_layer_drums4.flac` | Local only | Slices of the original |
| `work_audio/GAME_AUDIO_t0_drum_layer_bars_1-20.flac` | Local only | Drums from the original |
| `drums/t1-duet-r3/handover/` JSON, scripts and docs; `t1_drums_r3.mid` | Git; the MIDI in Git LFS | Parameters and notes of the synthesized t1 drum layer, no audio |
| `drums/t1-duet-r3/handover/listen/*.mp3` (2) | Local only | Synthesized, no game audio (checked), but no audio is published beyond the simulator bass |
| All other audio anywhere in this experiment | Local only | Prevent publishing recordings or mixes by mistake |
| `settings/basstgt.pkl` and all pickles | Local only | Loading untrusted pickles can execute code. Rebuild with `scripts/basstgt.py` from t1. |

Files built after the import sit beside `handover/` and follow the same rules: `settings/*.json` in Git, `midi/*.mid` and `midi/delivered/*.mid` in Git LFS (t1 v3.6: `settings/v36.json`, `midi/t1_notes14.mid`, `midi/delivered/sabgm_t1_transcription_v3_6.mid`).

Keep `scratch/` and `work/` local. Run `git lfs pull` before [restoring](restore.md). Add LFS rules for new binary formats before staging them.

## Check before each commit

    python3 -I tools/check_git_exclusions.py
    git status --short --ignored .

The script fails when a forbidden path is tracked or staged (it also catches `git add -f`). Then compare by hand with "Files that contain the game's original audio" in [../../handover/HANDOVER.md](../../handover/HANDOVER.md). Its tests: `python3 -m unittest discover -s tools -p 'test_*.py'`.

## Also never commit

Anything a restored working folder writes (`audio/`, `out/`, `export/`): the originals, every full recreation, every comparison file and the `*_original`, `*_drums` and `*_full_mix` review files. A recreation holds game audio because its drum layer is cut from the original. Keep working folders under `scratch/`.
