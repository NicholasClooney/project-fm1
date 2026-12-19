# Marinas metrics and blind A/B

`tools/marinas/score.py` scores a synthesized signal against a reference on six separate axes, and `tools/marinas/blindab.py` builds blind equal-loudness listening pages. Never collapse the scores into one number.

## score

`score(ref, syn, sr, mask=None) -> dict` (all values lower = better, 0 = identical). Inputs are mono (stereo is averaged) and truncated to the shorter length.

| key | what it sees | unit |
| --- | --- | --- |
| `multiscale_spec` | log-magnitude spectrum, FFT 512..4096, floor 80 dB under the reference peak | dB |
| `onset` | onset-strength (Bark flux) curve match, +-30 ms tolerance | 1 - correlation |
| `decay_env` | RMS envelope per low/mid/high band, 10 ms frames: decays and tails | dB |
| `harmonic_ratio` | tonal vs noisy/percussive energy balance per frame | 0..1 |
| `pitch_traj` | dominant-partial trajectory where both are audible | cents (cap 1200) |
| `perceptual` | Bark-band loudness (A-weighted, power^0.3), weighted by reference loudness | relative |

`mask` is per-sample (bool or 0..1). Any analysis frame touching a zero-weight sample is dropped, so notes with unconfirmed pitch can be frozen out. `pitch_traj` is a dominant-peak tracker: meaningful on solo lines and excerpts, coarse on dense mixes. Compare scores only for the same reference, alignment and mask.

## equal loudness

`loudness_db(x, sr)` is a gated A-weighted level. `equal_loudness(a, b, sr)` and `match_loudness([..], sr)` bring signals to the same level, scaling all down together if the peak would clip.

## blindab

`build_set(out_dir, trials, sr, seed, title, key_path)`; each trial is `{"name", "candidates": {id: array|wav path}, "reference": optional}`. It writes `index.html` (audio tags, preference radios) and `index.md` with neutral file names (`audio/t01_a.wav`), randomized labels, and level-matched audio. The key goes to a separate file (default `<out_dir>-key.json`, outside the page folder). `unblind(key, answers)` maps answers like `{"t1": "A"}` back to candidate ids. Keep output under `scratch/` (audio is not tracked).

Run tests: `python -m unittest discover -s tools/marinas/tests -t .` (needs numpy and scipy).

## F/G page

`python -m tools.marinas.ab_marinas --out ../../scratch/marinas-lab/ab/<name> --cand F=f.wav --cand G=g.wav --ref reference/clip.wav --segment 0:9 --segment 9:18 [--seed N]` makes one blind trial per segment (original shown as unshuffled reference), the key at `<out>-key.json` and the six-axis scores vs the reference at `<out>-scores.json`. First run: F vs refit, `../../scratch/marinas-lab/ab/f-vs-refit` (the two are near-identical, as expected).
