# Restoring a working folder

The scripts in `handover/scripts/` carry hard-coded Linux paths. `handover/restore_workdir.sh` copies them into a new working folder and rewrites the paths. This doc lists what it needs and how to run it on a Mac. Results of the first Mac run: [../research/mac-restore-check.md](../research/mac-restore-check.md).

## Inputs

1. Run `git lfs pull` with Git LFS installed for MIDI, voices and the t1 simulator bass. Git also supplies scripts, settings and note lists.
2. Copy only the two `work_audio/GAME_AUDIO_*.flac` files from the local handover into `handover/work_audio/`. Rebuild `settings/basstgt.pkl` with the restored `basstgt.py` when needed. See [git-exclusions.md](git-exclusions.md). The source archive is `stone-age-music-handover.zip` (sha256 `4d5f1bf127582ee9351beb9ea37941d360de66ac7714a014c7f33927bc434d5a`).
3. The ten original tracks as `sabgm_<track>.wav` (s1 b0 b1 t0 t1 f0 f1 d0 d1 d2), 44.1 kHz stereo. On the user's Mac:
   - `~/Desktop/stone-age-shortlist/wav/` holds the ten WAV files the first check used.
   - `~/Desktop/stone-age-shortlist/ogg/` holds the same ten tracks as ogg.
   - The originals are in the game project, `../projects-stone-age/client/assets/legacy/music/` beside this repository.

   A WAV decoded again from the ogg may differ by a few samples from the ones in `wav/`; that has not been tested, so prefer `wav/` when comparing against recorded results.

## Tools

Python 3 with numpy, scipy, librosa, soundfile, mido and matplotlib (declared in `pyproject.toml`), ffmpeg, and for the FM1 simulator the Xcode command line tools.

`uv run` does not work in this folder at the moment: the root uv workspace fails because `experiments/fm1-ram-portal` has no `pyproject.toml`. Until that is fixed, use a venv in `scratch/`:

    uv venv --python 3.12 scratch/venv
    uv pip install -p scratch/venv/bin/python numpy scipy librosa soundfile mido matplotlib

## Restore and check

From `experiments/stone-age-decode`, one command restores into `scratch/work` and runs both checks without opening a window or playing sound (about two minutes):

    sh tools/restore_check.sh ~/Desktop/stone-age-shortlist/wav > scratch/restore-check.log 2>&1 &

Expected output is in the check doc. To restore only:

    sh handover/restore_workdir.sh scratch/work ~/Desktop/stone-age-shortlist/wav ../../lib/fm1-core

Then work inside `scratch/work` with the commands in the guide's "Running it" section, using `../venv/bin/python -I` in place of `python3 -I`.

t1 v3.6 is not part of the handover scripts: render and score it with `tools/t1_v36.py` ([../research/t1-v3.6.md](../research/t1-v3.6.md)).

## Things to know

- The restored scripts contain the working folder's absolute path. Moving the folder breaks them: restore again.
- The working folder fills with game audio (`audio/`, `out/`, `export/`). Keep it under `scratch/`, which is gitignored.
- The restore copies `lib/fm1-core/emu.py` and its msfa source into `fm1sim/`; on a Mac the simulator compiles itself on first use.
- `fmbass.py` and `fmbass2.py` load `settings/basstgt.pkl` with pickle. The copy in the zip holds only numpy arrays (checked with `pickletools`, not loaded). Check any other pickle the same way before loading it.
- Not everything can be rebuilt from the bundle: the steps behind t0's drum layer are described in the guide but their inputs were not handed over; the finished result is in `work_audio/`. The reference bass stem for `fmbass_render.py` is missing too, but t1's FM1 bass no longer needs it: `tools/t1_bass_from_syx.py` renders it from the voice file ([../research/t1-bass-from-syx.md](../research/t1-bass-from-syx.md)).
