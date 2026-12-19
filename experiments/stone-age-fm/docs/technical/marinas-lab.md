# Marinas lab tooling

Python tools in `tools/marinas/` for the Stone Age instrument library: excerpt selection, resumable overnight runs, clustering. Audio and run output live under `scratch/marinas-lab/` (git-ignored); only code, tests and docs are tracked.

## Setup

`uv venv ../../scratch/marinas-lab/venv && uv pip install --python ../../scratch/marinas-lab/venv/bin/python numpy scipy scikit-learn pytest`. Run from experiments/stone-age-fm: `../../scratch/marinas-lab/venv/bin/python -m pytest tools/marinas`.

## Excerpt selector (`excerpts.py`)

`python -m tools.marinas.excerpts --stems ../../scratch/stems --out ../../scratch/marinas-lab/excerpts.json` scans the Demucs stems of all 26 tracks (about 7 s) and lists the cleanest 4 s windows per instrument class, at most 2 per track and never overlapping.

- Class = Demucs stem refined by window features: `bass-sub`, `bass-synth`, `drums-noisy`, `drums-tonal`, `lead-voice`, `other-pluck`, `other-sustain`.
- Clean score = stem share of the four-stem energy x active fraction x (1 - 0.5 x bleed) x level, where bleed is the envelope correlation with the other stems.
- Note: Demucs stems of synth game music leak, and the profile's instrument labels (`profiles/stoneage-instruments.json`) often sit on a different stem than the sound (synthesizer on `bass`). Treat classes as hints and confirm by listening.

## Runner and clustering (`runner.py`, `cluster.py`)

`python -m tools.marinas.runner --fn module:function --out ../../scratch/marinas-lab/overnight [--seeds 0 1] [--hours 8] [--retry-failed]` runs one job per Marinas track (`sabgm_t0` first) and one shared job per instrument class and seed. The job function returns `params`, multi-dimensional `scores` (and `per_excerpt_scores` for class jobs), `evals`, `seed`.

- Each job writes `<id>.json` atomically with params, seed, wall time, status; failures are kept with their trace. A rerun skips finished and failed jobs; `--retry-failed` redoes failures. `run.log` has one line per job.
- `cluster.cluster_presets` k-means over bound-scaled params; `rank_shared` lists per class coverage, median and worst per score dimension, never one number.

## Overnight driver (`night.py`, `night.sh`)

One unattended pipeline: excerpts (10 tracks) -> `autoscore.py` rough transcription (unconfirmed pitches are down-weighted) -> rounds of `fit.fit_round` (Marinas clip gets 3x the rounds; one shared `MultiInner` job per class, last excerpt held out) until `--until` minus a 25 min reserve -> finalize: Marinas F vs top-3 G renders with six-axis scores on train, held-out bar 3 and later bars, preset clustering per class, solo demos and a new melody per preset, blind A/B pages and `LISTEN.md`.

- Launch from experiments/stone-age-fm (the data and venv are in the root `scratch/`): `nohup caffeinate -i tools/marinas/night.sh ../../scratch/marinas-lab/night 07:30 > ../../scratch/marinas-lab/night.out 2>&1 &`. Run it from a checkout that has `tools/marinas`.
- `python -m tools.marinas.night status --out ../../scratch/marinas-lab/night` prints about 10 lines. `--smoke` does one short round per job.
- Every round saves `jobs/<id>.json` atomically; the wrapper restarts a crashed driver, which resumes. A failing job is retried 3 times, then skipped; failures stay in `failures.log`. `FINISHED` marks the end; a step that keeps failing is given up after 3 attempts.
- Limits: the registry holds F's Marinas instruments only (bass, drum, woodblock, tone, flute), so class fits reuse them on auto-transcribed excerpts; flute timbre is frozen and is recorded as a single fixed preset.

## G core and fit

Score/timbre/render/fit split, ablations and the F vs G table: [Marinas G fit](marinas-g-fit.md).
