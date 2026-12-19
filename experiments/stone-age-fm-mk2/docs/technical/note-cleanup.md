# Scripted note clean-up and round 3

Summary: `tools/cleanup_notes.py` snaps transcribed onsets to detected stem onsets, drops octave and twelfth duplicates and applies a velocity threshold, for all 26 stems, cached. On the t0 window it removes about 6% of the notes and changes the match against V7 very little: the raw notes already line up with the stem onsets (median lag 7 ms, not the 50 to 85 ms seen against V7), so that lag is mostly V7's grid, not transcription delay. Round 3 puts raw, cleaned and V7 notes in the same FM layer on the c06 anchor.

## Run

From `experiments/stone-age-fm-mk2/` (stems cached by `tools/transcribe_all.py`, index in `scratch/stems/index.json`):

```
uv run python tools/cleanup_notes.py [--min-vel N] [--stems other,bass]   # all stems, cache in scratch/cleaned/
uv run python tools/compare_v7.py --sweep                                  # scratch/cleanup-vs-v7.md
uv run python -m candidates.build_round3 && uv run python -m review --round 3 --port 8031
uv run python -m unittest discover -s tools -p "test_*.py"
```

Steps and parameters are in the module docstring (`Params`). Cache key = parameters + bytes of the raw midi and stem wav. `min_vel` default 40: the value on the plateau of the t0 sweep with the best F1 against V7 (lowest of the tied values); this is one stem and one reference, so treat it as a default, not a fit.

## t0 window vs V7 (matched / extra / missing, onset within tolerance)

"all other" vs V7 Air+Dry (36 notes), "Air" = notes at or above midi 66 vs V7 Air (8 notes).

| pair | notes | tol 50 ms | tol 80 ms |
|---|---|---|---|
| all other | raw (50) | 30 / 20 / 6 | 32 / 18 / 4 |
| all other | cleaned (47) | 31 / 16 / 5 | 32 / 15 / 4 |
| Air | raw (12) | 6 / 6 / 2 | 6 / 6 / 2 |
| Air | cleaned (10) | 5 / 5 / 3 | 5 / 5 / 3 |

Exact pitch at 80 ms, all other: raw 21 / 29 / 15, cleaned 20 / 27 / 16. Reading: cleaning trims extras (18 to 15) and costs one matched Air note (a harmonic removal or the threshold hit a true note). Most of the remaining extras are real transcriber errors or notes V7 left out; this pass does not fix wrong pitches. The min_vel sweep: no effect up to 30, F1 0.77 at 40 and 50, 0.61 at 60.

## Round 3

`candidates/build_round3.py`: c06 anchor (reference_only control) + the same layer fed with V7 Air notes, raw and cleaned notes, each as "all other" and "midi >= 66 only", for the c11 voice and the best searched voice. Candidates correlating at 0.98 or more with one already in the round are dropped and listed in the manifest (`dropped`). Output `scratch/rounds/round3/`, served on 8031 (`ts-serve 8031`).
