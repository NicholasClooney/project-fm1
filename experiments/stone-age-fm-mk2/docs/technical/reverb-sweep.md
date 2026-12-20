# Reverb sweep and the reverb round

Summary: `candidates/sweep_reverb.py` sweeps 289 cells around r4-08 (c11 layer, hall reverb 2.5 s, +6 dB) and `candidates/build_round5.py` turns the best into a review round. The sweep is cached and takes about 40 s. Numbers rank candidates; only the user's ears say what is good. **Naming note:** `build_rounds.py` also writes `scratch/rounds/round5` to `round7` (layer-rounds.md); in this worktree the reverb round uses `round5`, so `build_round5` writes a marker file (`.built-by-build_round5`) in the round dir and refuses to write where a `mapping.json` or `results.json` exists without it; use `--out` elsewhere or `--force`.

## Sweep

Grid: rt60 2, 3, 4, 6 s; wet 0.9, 1.4 (wet RMS over dry RMS); pre-delay 0, 40 ms; high-pass on the reverb send off, 300, 600 Hz; high-pass on the layer off, 250 Hz; layer gain +3, +6, +9 dB over the high-band fit; plus the r4-08 control cell. The reverb tail is normalised before the send high-pass, so the filter removes low content instead of being compensated.

Score per cell, clip RMS-matched to the original window: the ridge ear model ([ear-model.md](../research/ear-model.md)); the high-band (>1 kHz, inside note spans) energy, the energy above 1 kHz in the gaps between notes (tail) and the 150 to 500 Hz energy (mud), all in dB against the original (0 is the same). Composite = ear - 0.1 * (|hb| + |tail| + |mud|). Cells go to `scratch/sweep_reverb/cells.jsonl`; start, end and wall time to `scratch/sweep_reverb/timing.log`.

```
nohup uv run python -m candidates.sweep_reverb > scratch/sweep_reverb/run.log 2>&1 &
uv run python -m candidates.build_round5      # control + 4 FM1-reproducible + 3 other + synthetic anchor
uv run python -m review --round 5 --port 8040
uv run python -m unittest candidates.test_sweep_reverb
```

## What the FM1 can reproduce (all unverified on hardware)

| setting | FM1 | label |
|---|---|---|
| rt60 up to 4 s, wet | reverb CC 5 to 7 (space, decay, mix) | `cc` |
| layer high-pass | filter CC 0 to 3, type high; cutoff to Hz unmeasured, also cuts the dry layer, position relative to the reverb unknown | `cc+filter` |
| rt60 above 4 s | beyond the searched decay range; CC 6 maximum not measured | `no` |
| pre-delay, high-pass on the reverb send only | none | `no` |

## Limits

- The ear model is weak (LOO rho 0.52 on 25 ratings, none from round 4 yet), and the spread across the sweep is small. It prefers +3 dB, while the user rated +6 dB best, so treat gain with suspicion.
- Round 5 fits the level on the same 4.9 s window as before; one clip only.
- The sweep cache key is the cell parameters only. After refitting the ear model or changing the anchor, target stem or notes, delete `scratch/sweep_reverb/cells.jsonl`.
