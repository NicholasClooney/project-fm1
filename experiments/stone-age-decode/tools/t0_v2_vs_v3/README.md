# t0 v2 against v3: analysis scripts

The scripts behind [../../docs/research/t0-v2-vs-v3.md](../../docs/research/t0-v2-vs-v3.md). They only read audio and print or write measurements to `scratch/m911/`; the results quoted in the doc are kept in `t0/v2-vs-v3/`.

They expect three links in the experiment's `scratch/`:

- `orig`: the folder with the lossless `sabgm_t0.wav`.
- `m91w`: this experiment's folder in a checkout of branch `m91-t0-instrument-split` (for `tools/t0_v3*.py`, the v3 parts in `scratch/v3/out/` and the restored v2 in `scratch/work/`).
- `venv`: a Python with numpy, scipy, soundfile and librosa.

Run from `scratch/`, for example `venv/bin/python -I ../tools/t0_v2_vs_v3/notecheck.py`.

| Script | What it does |
|---|---|
| `lib.py` | constants, loaders, the single-overtone filter |
| `roll.py` | text piano roll of a bar against the drum-only bar |
| `peaktrack.py` | strongest peak over time in a pitch range |
| `cells.py` | notes missing or extra per sixteenth |
| `notecheck.py` | every v2 and v3 mallet note against the original |
| `slides.py` | where each melody note starts in pitch and when it settles |
| `cancel.py` | shows that subtracting the drum-only bar does not isolate the parts |
| `voice.py`, `detune.py` | attack, fade, pulse, overtones; the two detuned voices and their stereo split |
| `ring.py` | how long each note rings, per sixteenth |
| `pluck.py` | v3's plucked string pattern against the original |
| `ladder.py` | score ladders and the section by band table |
| `layers.py` | where each bar of v2's drum layer comes from, deep drum match, bars 25 and 26 |
| `clips.py`, `clips_experiments.py` | the listening files on the Desktop (game audio, local only) |
