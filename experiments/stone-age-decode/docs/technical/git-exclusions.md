# What stays out of Git

project-fm1 is public. Code and docs are committed; nothing cut from the game recording and no transcription data is. This doc lists the excluded files, where they live locally, and the check to run before each commit.

## Check before each commit

    python3 -I tools/check_git_exclusions.py
    git status --short --ignored .

The script fails when a forbidden path is tracked or staged (it also catches `git add -f`). Then compare by hand with "Files that contain the game's original audio" in [../../handover/HANDOVER.md](../../handover/HANDOVER.md). Its tests: `python3 -m unittest discover -s tools -p 'test_*.py'`.

## Excluded files

All of these came in the handover zip, are ignored by this experiment's `.gitignore`, and stay in place locally so the restore works.

| Path under `handover/` | Files | Why |
|---|---|---|
| `work_audio/GAME_AUDIO_t1_drum_layer_drums4.flac` | 1 | game audio: t1's drum layer, slices of the original |
| `work_audio/GAME_AUDIO_t0_drum_layer_bars_1-20.flac` | 1 | game audio: t0's drum layer, the original's bars 1 to 4 |
| `work_audio/synth_only_t1_fm1_bass_v3_5.flac` | 1 | audio (simulator output, no game audio) |
| `midi/*.mid` | 7 | MIDI: the note files the t1 renders read |
| `midi/delivered/*.mid` | 10 | MIDI given to the user |
| `midi/delivered/*.syx` | 6 | FM1 voice dumps delivered with the MIDI |
| `notes/*.json` | 4 | note lists exported for the review page |
| `settings/t0_v1_notes_full.json` | 1 | note list: about 5000 fragments from the recording's own spectral peaks |
| `settings/t0/notes_*.json` | 3 | note lists: t0's fitted notes |
| `settings/t0/cand_*.json`, `onsets_*.json`, `leadscan_*.json` | 9 | note lists: candidate and detected notes |
| `settings/basstgt.pkl` | 1 | binary pickle of measurements, not audio |

44 files. The other 125 files of the zip are committed: the two Markdown files, `restore_workdir.sh`, 88 files in `scripts/`, 32 in `settings/` and `work_audio/`'s `.gitignore` and `README.txt`.

Three groups go beyond the letter of the import brief ("MIDI files, note lists, the drum cuts, every audio file"), on the cautious side. Un-ignoring one is a one-line change if the user decides otherwise:

- the `.syx` voice dumps, because they sit in `midi/`;
- the note lists inside `settings/`, because they are the same kind of data as `notes/`;
- the pickle, because a public repository should not carry a binary that runs code when loaded. `handover/scripts/basstgt.py` rebuilds it from the original t1.

Still committed and worth knowing: `handover/scripts/gen_t1.py`, `gen_t1_v2.py` and `t0notes.py` contain hand-written notes as code, and the fit files in `settings/` hold one loudness value per note without pitches.

## Also never commit

Anything a restored working folder writes (`audio/`, `out/`, `export/`): the originals, every full recreation, every comparison file and the `*_original`, `*_drums` and `*_full_mix` review files. A recreation holds game audio because its drum layer is cut from the original. Keep working folders under `scratch/`.
