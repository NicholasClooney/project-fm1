# Pairwise review (M30 part D)

Summary: a phone page for fast "which is closer to the original" judgements. Each trial plays two 3 s stereo clips, you tap A, B or Same, and a Bradley-Terry fit chooses the next pair. Aim: 50 pairs in about 5 minutes. It ranks the pool; it does not say what is good in absolute terms.

## Run

```sh
uv run python tools/build_pairwise_pool.py --cands-subdir axes/candidates2   # scratch/pairwise: 21 clips, 5.6 MB (numpy, scipy)
uv run python -m review.pairwise --port 8040 --trials 50    # --new starts over, old results are renamed
tailscale serve --bg --https=8040 8040                      # phone URL; "ts-serve 8040" in fish, "ts-serve 8040 off" stops it
uv run python -m unittest review.test_pairwise review.test_server; node --check review/pairwise.js
```

Stdlib only for the page and server (`review/pairwise.py`, `pairwise.html`, `pairwise.js`); only the pool builder needs numpy.

## Pool

All clips are 3.0 s of one fixed window of the t0 original (start 1.0 s, 22,050 Hz stereo, 10 ms fades; mono sources are copied to both channels, 44,100 Hz sources decimated by two), so nothing but the sound differs. The original excerpt is playable at any time.

- Part C one-axis candidates (`scratch/axes/candidates`): base, notes-step, timbre-step, space-step, level-step (kind `axis`).
- The two top-rated candidates of rounds 3, 4 and 5 (kind `earlier-round`). Those rounds were mono, so they have no stereo image.
- Part A degraded clips of the original at level 3, seed 0, one per axis, as known damage (kind `anchor`, weight 0.6), plus the undamaged excerpt (`reference-check`, weight 0.5, must rank first).

Loudness is not matched: level is one of the axes being judged.

## Selection and fit

- Fit: MAP Bradley-Terry, Gaussian prior sd 2, "same" counts half a win to each clip. Standard error of a clip comes from the Fisher information.
- Next pair: maximise p(1-p) times the summed variance of the two clips (close and uncertain), times the mean clip weight. Halved when it shares a clip with the previous trial. A pair is only asked again once every pair has been asked. A/B side is random.
- All clips are decoded once at start (about 5 MB), so a trial never waits on the network. Undo removes the last answer.
- On a simulated noisy user (21 clips, 50 answers) the fit recovers the true order with Spearman about 0.8, so 50 pairs give a coarse ranking, not exact places.

## Blind

The page sees opaque codes (`k01`...) only, never ids, kinds or file names. The ranking panel shows codes, score, standard error and number of comparisons. Codes are stored in `results.json` so a resumed session keeps them.

## Results

`scratch/pairwise/results.json`, rewritten after every answer: `answers` (ids, which was A, choice, time), `ranking` (id, kind, label, score, se), `done`, `total`. Scores are relative (mean 0), in Bradley-Terry log-odds units.
