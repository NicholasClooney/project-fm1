# Marinas lab tooling

Python tools in `tools/marinas/` for the Stone Age instrument library: excerpt selection, resumable overnight runs, clustering. Audio and run output live under `scratch/marinas-lab/` (git-ignored); only code, tests and docs are tracked.

## Setup

`uv venv scratch/marinas-lab/venv && uv pip install --python scratch/marinas-lab/venv/bin/python numpy scipy scikit-learn pytest`. Run from the repo root: `scratch/marinas-lab/venv/bin/python -m pytest tools/marinas`.

## Excerpt selector (`excerpts.py`)

`python -m tools.marinas.excerpts --stems scratch/stems --out scratch/marinas-lab/excerpts.json` scans the Demucs stems of all 26 tracks (about 7 s) and lists the cleanest 4 s windows per instrument class, at most 2 per track and never overlapping.

- Class = Demucs stem refined by window features: `bass-sub`, `bass-synth`, `drums-noisy`, `drums-tonal`, `lead-voice`, `other-pluck`, `other-sustain`.
- Clean score = stem share of the four-stem energy x active fraction x (1 - 0.5 x bleed) x level, where bleed is the envelope correlation with the other stems.
- Note: Demucs stems of synth game music leak, and the profile's instrument labels (`profiles/stoneage-instruments.json`) often sit on a different stem than the sound (synthesizer on `bass`). Treat classes as hints and confirm by listening.
