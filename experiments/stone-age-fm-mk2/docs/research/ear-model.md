# Ear model

Summary: a small ridge model that predicts the user's blind rating (1-5) of a candidate from audio features measured against the original. **It is only for ranking and pruning search output. It never says a candidate is good; only the user's ears do.** With 25 ratings it is weak.

## What it is

`tools/ear_model.py`: features per candidate vs its original (mono, 22.05 kHz, trimmed to the shorter): multi-resolution STFT distance (spectral convergence and log-magnitude, FFT 512/1024/2048), high-band (>1 kHz) energy share ratio, spectral centroid ratio, attack (positive log-spectral flux) ratio, tail ratio (depth of gaps between notes, 10th percentile over median frame level), and note match (frame-wise pitch-class cosine, weighted by original energy). Ratios are logs, so 0 means "same as the original". Features are standardised, then ridge regression on the rating. Features are cached in `scratch/ear/features.json` (keyed by file path, size and mtime); the model is `scratch/ear/model.json`.

## Data

25 rated candidates: round 0 (12, audio in the review candidates folder), round 1 (4 rated of 10), round 3 (9). Round 2 has no results. Pooled across rounds even though each round has its own original window.

## How well it predicts (leave-one-out, Spearman)

| model | LOO rho |
|---|---|
| ridge alpha 0.1 / 1 / 3 | 0.44 / 0.40 / 0.49 |
| ridge alpha 10 (chosen) | 0.52 |
| ridge alpha 30 / 100 | 0.46 / 0.19 |

Alpha was chosen on the same LOO, so 0.52 is a little optimistic. Single features against rating (Spearman, no fit): STFT spectral convergence -0.61, note match +0.50, high-band ratio -0.42, log-magnitude -0.36, attack +0.16, centroid -0.03, tail 0.00.

## Reading

- Better than chance but noisy at n=25: expect it to separate clear failures from decent candidates, not to order the top few.
- The plain STFT spectral-convergence distance alone (-0.61) beats the fitted model's LOO (0.52): the model is not yet adding value over one distance. Revisit when rounds 4+ are rated.
- Centroid, attack and tail carry nothing here. Keep them only if more data says otherwise.
- Use: drop the bottom of a search's output before it reaches a review round, and sort a round's candidates. Do not gate on a threshold, and never report its score as quality.

## Use

```
uv run python tools/ear_model.py fit --round RESULTS.json:AUDIO_DIR [--round ...]   # AUDIO_DIR holds <id>.wav and original.wav
uv run python tools/ear_model.py rank DIR [--original ORIGINAL.wav]                  # best first
```

In Python: `ear_model.score(candidate_wav, original_wav)`. Tests: `uv run python -m unittest discover -s tools -p "test_ear_model.py"`.
