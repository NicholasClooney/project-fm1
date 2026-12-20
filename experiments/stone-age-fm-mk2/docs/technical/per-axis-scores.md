# Per-axis scores and the Pareto layer search (M30 part C)

Summary: `axes/` scores an FM layer on four separate axes against the Demucs `other` stem (notes, timbre, space, level), searches each axis on its own plus a Pareto front, and picks candidates that differ on one axis by a clear step. Scores rank candidates only; they are not quality and not a "% restored". Only the user's ears say what is good, and the steps below are assumed audible until rated.

## Axes (`axes/scores.py`, lower is closer, 0 = same)

| axis | what | unit |
|---|---|---|
| notes | pitch-class cosine plus onset-flux correlation against the stem: `(1 - chroma) + (1 - onset corr)`. Cheap proxy inside the search; the real match is `axes/transcribe.py` (basic-pitch on the layer vs the stem's transcription: onset, pitch-class, exact and octave-tolerant F1) | 0 to 2 |
| timbre | per-note spectral shape (48 log bands, each note's mean level removed) vs the stem, mean abs dB, only on notes where the stem is exposed (stem at least 3 dB over the rest of the mix, original minus stem, in the note's first three partials; fewer than 5 exposed notes falls back to all) | dB |
| space | blind RT60 of the >1 kHz envelope (octaves off the stem's), tail depth (6 dB = 1), and for stereo the side level above 1 kHz (6 dB = 1) and L/R correlation (0.25 = 1) | sum, 1 about a doubling or 6 dB |
| level | energy above 1 kHz inside the note spans vs the stem, abs dB | dB |

Level is deliberately free (a gain knob in the search), so it reaches 0 and does not trade against the others; the other axes are level-invariant. Timbre, notes and level use the mid channel.

## Stereo (`axes/stereo.py`)

The t0 ogg is 22050 Hz stereo already; the Demucs stem window is 44100 Hz stereo, resampled to 22050. Measured on the t0 window: original side/mid above 1 kHz -7.1 dB with L/R correlation 0.80; the `other` stem side/mid above 1 kHz -7.2 dB (all bands -5.0) with correlation 0.53, so the stem is much wider than the mix. The layer renders in stereo: constant-power pan on the dry signal and a hall reverb per channel whose width mixes two independent noise IRs (0 = same tail both sides, 1 = independent). The FM1 has a pan and reverb CCs; width is a render choice, unverified on hardware.

## Search (`axes/search.py`)

Space: the voice space of `candidates.search` plus rt60 (0.3 to 4 s), wet, gain_db (-12 to 12), pan, width. Each generation mutates five groups of parents: the 12 best on each single axis (four groups) and the Pareto front (epsilon grid per axis), so each axis is optimised separately and the front keeps the trade-offs. Seeds: top 20 of `other_raw` and of `other_reverb`, every `.vced` in `lib`'s voices folder and `scratch/axes/seed_voices/`, and 600 random points. Cached in `scratch/axes/<tag>.jsonl`, resumable, stops on a wall cap or when the sum of the four per-axis bests (in step units) gains under 0.05 in 10 min.

```
nohup uv run python -m axes.search --workers 8 --max-minutes 40 --plateau-minutes 10 > scratch/axes/run.out 2>&1 &
uv run python -m axes.pick --tag axes --targets TARGETS_DIR     # Pareto set, candidate wavs, transcription, held-out
uv run python -m unittest axes.test_scores axes.test_pareto axes.test_search axes.test_transcribe axes.test_targets axes.test_pick
```

## Result (run of 20 Dec 2026, 8 workers)

61,836 evaluations in 1,160 s (about 53 per second), stopped by the plateau rule. Pareto set: 471 points. Best on each axis alone, with what the others cost at that point:

| optimise | notes | timbre dB | space | level dB |
|---|---|---|---|---|
| notes alone | **0.42** | 7.7 | 5.0 | 10.0 |
| timbre alone | 0.67 | **3.92** | 1.3 | 3.7 |
| space alone | 0.64 | 12.9 | **0.005** | 2.9 |
| level alone | 0.97 | 12.0 | 9.6 | **0.0** |

Notes and timbre pull against each other (best notes costs 3.7 dB of timbre). Space and level are easy to satisfy alone; space only costs timbre through the voice.

## Candidates (`scratch/axes/candidates/`, audio never in git)

One balanced base and four variants, each differing on one axis by at least the step (notes 0.15, timbre 2 dB, space 0.6, level 3 dB; other axes held within a quarter of a step, widened to one step when needed). Stereo wavs at the original's RMS; `report.json` has every number.

| id | notes | timbre dB | space | level dB | rt60 / side dB / corr (stem 0.92 / -7.2 / 0.53) | transcription F1 (exact / octave) | held-out mean notes, timbre, space, level | single-note target dB (good / weak) |
|---|---|---|---|---|---|---|---|---|
| base | 0.56 | 4.63 | 0.82 | 0.05 | 1.1 / -6.8 / 0.63 | 0.57 / 0.57 | 0.71, 4.7, 0.90, 2.0 | 16.8 / 17.3 |
| notes-step | 0.74 | 4.96 | 0.97 | 0.19 | 1.2 / -6.8 / 0.62 | 0.45 / 0.47 | 0.84, 4.9, 0.87, 2.0 | 12.0 / 12.3 |
| timbre-step | 0.59 | 6.63 | 0.89 | 0.34 | 1.3 / -5.7 / 0.56 | 0.51 / 0.54 | 0.75, 6.4, 0.73, 1.7 | 14.0 / 14.0 |
| space-step | 0.60 | 4.78 | 1.45 | 0.54 | 1.2 / -4.6 / 0.39 | 0.71 / 0.73 | 0.66, 4.8, 1.14, 3.1 | 8.2 / 8.3 |
| level-step | 0.59 | 4.66 | 0.92 | 3.24 | 1.1 / -4.9 / 0.50 | 0.66 / 0.67 | 0.70, 4.6, 0.68, 5.3 | 16.6 / 17.3 |

Readings (all from numbers, none from ears):

- The in-search notes proxy does not track the transcription match: the worse-on-notes `space-step` has the best F1 (0.71), the best-on-notes base 0.57. Treat the proxy as weak; rate by ear before trusting either.
- Timbre against the stem and against the averaged single notes disagree: the base is close to the stem (4.6 dB) but 16.8 dB from the good single-note targets; `space-step` is 8.2 dB from them. The targets come from other tracks ([timbre-targets.md](timbre-targets.md): held-out t0 notes correlate only 0.2 to 0.3 with them), so this may mean the stem is not that instrument, or the targets are not t0's. Not resolved.
- Held-out windows 1 to 3 (the rest of the 19.59 s, voice not refitted): timbre holds (4.6 to 6.4 dB against 4.6 to 6.6 on the fit window), notes worsen by about 0.15, level drifts 2 to 5 dB because the gain is set against window 0's anchor RMS.
- `base`, `notes-step`, `timbre-step` and `space-step` were all selected within the other axes' tolerance; the `notes-step` also moves reverb (rt60 4 s, wet 1.2), so a rating difference there is not purely notes.

## Notes on the extra scope (M30 brief additions)

- Averaged timbre targets (`scratch/targets/v1`, grade good first, weak reported separately, t0 window excluded): used as a reporting column (`axes/targets.py`, provenance recorded in `report.json`), not yet inside the search loss.
- Presets: only the repo's own voices and any `.vced` in `scratch/axes/seed_voices/` are seeded (mapped to the nearest point of the search space). The FM1 factory Piano 4/7, electric piano, vibraphone and harp data is not in the repo; drop them there and rerun with a new tag.
- Dry-voice partial fit (partials 2, 3, 4, 6, 8 over time to carrier ratios and envelopes): not done. The search fits the whole voice at once.
- Octave ambiguity: the notes proxy uses chroma (octave-invariant); the F1 reports an octave-tolerant column. V7 Hands and Low are triggers, so they are not in the pitch score; the stem transcription is the reference.
- Not checked: a listening test. The one-axis steps are assumed audible.
