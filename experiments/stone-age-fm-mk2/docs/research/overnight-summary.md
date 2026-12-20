# Overnight summary (19 to 20 Dec 2026)

Summary: what ran overnight (the M28 FM layer search, the drum and bass fits, the M28-1 `other` stem search and the M29 reverb sweep), how long each took, and what the numbers say. All scores are distances to the original or Demucs stems (lower is closer) or ridge ear-model scores (higher is better). They rank candidates; only the user's ears say what is good.

## Timeline

| job | start | end | wall | evals | result |
|---|---|---|---|---|---|
| M28 layer search on anchor c06 (`candidates.search`, worktree m28-b) | 22:50 | 23:02 | 12 min | 50,229 | best loss 0.951 to 0.604 (lsd 6.7 to 4.3 dB, onset 0.83 to 0.90, chroma 0.89 to 0.92) |
| M28-1 `other` stem search, tag `other_raw` (`candidates.search_other`, worktree m28-1-c, pid 37202/37212) | 23:32:14 | about 01:25 (stopped by hand) | 6,814 s (113.6 min) of a 600 min budget | 1,029,318 | best loss 2.453 to 1.149 (lsd 17.8 to 6.9 dB, onset 0.56 to 0.68, chroma 0.76 to 0.86) |
| FM drums and bass fit (`candidates.synth_drums_bass`, worktree m28-1-g, 4 processes) | 23:55 | 00:07 | 12 min each | kick 63,071, snare 62,996, hat 62,902, bass 20,351 | see below |
| M29 reverb sweep (`candidates.sweep_reverb`) | 00:17:38 | 00:18:17 | 39 s | 289 cells | see below |

Times are local (GMT) from log and file times. The M28 search window of 12 min is the `run.log` span; its start is the first file time in the worktree.

## M28-1 `other` stem search (job 37202)

- Target: the Demucs `other` stem of the t0 window, whole stem (no mask), cleaned-up raw notes, one FM layer, 10 workers, seeded random sampling then a (mu+lambda) strategy.
- Trajectory: loss 2.453 at the base point, 1.493 after the first 600 random points (4 s), 1.156 at 300 s, **1.149 at 538 s** (n=92,738). Nothing improved in the remaining 105 minutes and about 935,000 further evaluations. The top 20 points are all within rounding of 1.149 (lsd 6.9 dB, onset 0.68, chroma 0.86).
- Reading: the search saturated inside 10 minutes. The remaining time found no better point in this parameter space and loss, so more wall time on the same setup is wasted. The next gains need a different loss, a changed space (the second search puts the r4-08 reverb inside the loss) or the user's ratings.
- The bare `other` stem is far from the stem (1.149) compared with the M28 search against the full mix window (0.604); the two targets differ, so the numbers are not comparable.

### How it was stopped

`search_other` has no signal handler. Only the main process writes the cache, one whole line per result in append mode, so killing it loses at most the line in flight. SIGINT was ignored (the job was started in the background), so it got SIGTERM on the python parent (37212); `uv` (37202) and all 10 workers exited with it. The cache `scratch/search_other/other_raw.jsonl` in worktree m28-1-c was checked afterwards: 1,029,318 lines, every one parses as JSON, all keys unique, last line complete. A rerun with the same `--tag` resumes from it. The untracked scratch copy of `search_other.py` in m28-1-c was deleted; the tracked one is untouched.

## Drum and bass fit

Details in [synthetic-anchor.md](synthetic-anchor.md). Per-target best loss after 12 minutes: kick 1.519, snare 1.310, hat 1.456, bass 1.416 (all started near 2.0 and 1.9). Against the sample parts the FM drums are slightly worse (loss 2.089 against 1.786) and the FM bass is close (1.416 against 1.293). The synthetic anchor is 1.393 from the original window against 0.872 for the sample anchor c06.

## Reverb sweep (M29)

Details in [reverb-sweep.md](../technical/reverb-sweep.md). 289 cells around r4-08 (c11 voice, +6 dB layer, hall reverb 2.5 s) scored with the ridge ear model and a composite (ear minus 0.1 times the summed high-band, tail and mud errors in dB).

| | ear | composite |
|---|---|---|
| r4-08 control (the user's best, rated 4) | 1.90 | 1.46 |
| best cell the FM1 can reproduce with CCs | 2.09 | 1.87 |
| best cell overall | 2.12 | 1.98 |

The spread is small and the ear model is weak (LOO Spearman 0.52 on 25 ratings, none from round 4 yet), and it prefers +3 dB while the user rated +6 dB best. Treat these as a ranking for the review round, not a verdict.

## What improved, in one line each

- Layer fit against the `other` stem: loss 2.453 to 1.149, saturated after 9 minutes.
- Layer fit against the c06 window: loss 0.951 to 0.604.
- FM drums and bass: fitted, but not better than the samples (see above).
- Ear model: LOO Spearman 0.52 on 25 ratings; the plain STFT spectral convergence alone correlates -0.61 with the ratings, so the fitted model is not yet better than one distance ([ear-model.md](ear-model.md)).
- Reverb sweep: control ear 1.90 to 2.09 for the best FM1-reproducible cell.
- Layer fit under the r4-08 reverb: seeds 1.4517 to 1.1824, but the best searched ear score (1.70) stays under r4-08 (1.90), so no new round.

## Second search (M29 search2)

Details in [reverb-voice-search.md](../technical/reverb-voice-search.md). `candidates/search_other_reverb.py` seeds from the top 20 cached points of `other_raw` and renders each layer through the r4-08 hall reverb (rt60 2.5 s, wet 0.9) before scoring, so the voice is optimised under the right space.

| | value |
|---|---|
| seed loss under the reverb | 1.4517 (the same points score 1.149 dry) |
| best after search | 1.1824 |
| new evaluations | 288,129 at about 150 per second |
| wall time | 1,938 s (about 32 min) |
| stop | plateau stopper: gain 0.0047, under 0.005 in 30 min |

- Ranked the top 400 with the ear model: r4-08 control 1.90, best searched 1.70. None beat the control, so no round 9 was built.
- Reading: putting the reverb in the loss recovered most of the 0.30 the reverb costs the dry fit, but no searched voice ranks above the user's best (r4-08).
- Caveats: the ear model is weak (LOO Spearman 0.52 on 25 ratings); the search scores against the raw notes while the review rounds play the cleaned set.
