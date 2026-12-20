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

Space: the voice space of `candidates.search` plus rt60 (0.3 to 4 s), wet, gain_db (-12 to 12), pan, width. Each generation mutates five groups of parents: the 12 best on each single axis (four groups) and the Pareto front (epsilon grid per axis), so each axis is optimised separately and the front keeps the trade-offs. Seeds: top 20 of `other_raw` and of `other_reverb`, every `.vced` in the repo voices folder and `scratch/axes/seed_voices/` (the 128 factory voices), the best dry-fit voices (`--dryfit CACHE ...`), and 600 random points. Cached in `scratch/axes/<tag>.jsonl`, resumable, stops on a wall cap or when the sum of the four per-axis bests (in step units) gains under 0.05 in 10 min.

```
nohup uv run python -m axes.dryfit --targets TARGETS_DIR --workers 8 > scratch/axes/dryfit.out 2>&1 &      # stage 1
uv run python -m axes.stage2 --dryfit scratch/axes/dryfit.jsonl                                          # stage 2: space only
nohup uv run python -m axes.search --workers 8 --max-minutes 40 --plateau-minutes 10 --dryfit scratch/axes/dryfit.jsonl > scratch/axes/run.out 2>&1 &
uv run python -m axes.pick --tag axes --targets TARGETS_DIR     # Pareto set, candidate wavs, transcription, held-out
uv run python -m unittest axes.test_scores axes.test_pareto axes.test_search axes.test_transcribe axes.test_targets axes.test_pick
```

## Stage 1: dry voice fit from partial tracks (`axes/partials.py`, `axes/dryfit.py`)

Before any space, the dry voice is fitted to the averaged single-note targets ([timbre-targets.md](timbre-targets.md); `scratch/targets/v1`, grade good: pitches 58, 62, 69, 76, 77, 82, 84, 88; provenance recorded in the output). For each note the level of partials 1, 2, 3, 4, 6, 8 at six times after the onset (attack and decay) and each partial's detune in cents are compared (mean abs dB over the target's valid cells, plus 0.2 dB per cent of detune error). Train pitches 58, 69, 77, 84 drive the search; 62, 76, 82, 88 are held out and stored beside every point. Seeds: c11, the repo voices, the 128 FM1 factory voices, earlier search points, 600 random. 50,090 points in 10 min, 8 workers.

| voice | train dB | held-out pitches dB |
|---|---|---|
| c11 | 13.8 | 10.5 |
| best raw FM1 factory voice (BASS 3) | 11.2 | 10.3 |
| factory PIANO 7 / PIANO 4 (raw) | 13.3 / 14.5 | 12.2 / 13.5 |
| fitted (`dryfit2`) | 7.2 | 6.9 |

The c11, factory and fitted rows are reproducible: `uv run python -m axes.dryfit --targets TARGETS_DIR --rank-bank scratch/axes/seed_voices` writes every raw factory voice's distances to `scratch/axes/rank_bank.json` (c11 and the fitted voices come from `dryfit.mean_distance`).

The held-out pitches fit nearly as well as the train pitches, so the fit generalises across pitch. It does not say the targets are t0's instrument ([timbre-targets.md](timbre-targets.md): held-out t0 notes correlate only 0.2 to 0.3 with them).

Stage 2 (`axes/stage2.py`) freezes the fitted voice and searches only space and level. Result (7,999 points, front 23): balanced point notes 0.77, timbre 7.8 dB, space 0.48, level 0.03 (rt60 3.9 s, wet 0.97, width 0.95). Against the stem this is far worse than the stem-driven search (timbre 3.9 dB, notes 0.42 to 0.6): **the voice that matches the averaged notes does not match the Demucs stem, and the reverse.** Which one to trust is the user's ear's call; the candidates below follow the stem.

## FM1 factory bank (`axes/factory_bank.py`)

`m-vave/fm1_open`, commit 1c93fc6b3cf8a121b0cd1f96c117583972779087, `app/fm_factory.inc`: "M-VAVE original V15 factory DX7 bank", 128 voices (PIANO 1 to 8, ORGAN, SYN LEAD, SYN PAD, GUITAR, BASS, WOODWIND, BRASS, STRING and others), decoded read-only (nothing from that repo run) and checked against the sha256 the file pins for the expanded bank (`ecad0b86...6aad25`). It is M-VAVE's own bank in DX7 format, not the Yamaha ROM1A (no E.PIANO 1 or VIBES names). The 155-byte voices and a provenance README (commit, file sha256, name table) are in `scratch/axes/seed_voices/`, not in git. Real FM1 PIANO 4 and 7 exist; as raw voices they are mid-pack on the partial fit. The search space keeps one operator shape (organ-darker), so a factory voice seeds the nearest point of it; raw voices are scored exactly only in `dryfit.rank_bank`. Adding the algorithm to the space is the next step if the factory voices are wanted as voices, not seeds.

## Result of the axes search, run 2 (seeds: repo and factory voices, both dry fits)

79,761 evaluations in 1,413 s, stopped by the plateau rule; Pareto set 381 points. Best on each axis alone, with the cost on the others:

| optimise | notes | timbre dB | space | level dB |
|---|---|---|---|---|
| notes alone | **0.42** | 7.8 | 5.4 | 1.2 |
| timbre alone | 0.68 | **3.90** | 1.2 | 14.3 |
| space alone | 0.99 | 7.8 | **0.10** | 5.8 |
| level alone | 1.06 | 12.8 | 5.2 | **0.0** |

Notes and timbre pull against each other (best notes costs about 4 dB of timbre). Run 1 (before the factory and dry-fit seeds) reached the same per-axis bests (notes 0.415, timbre 3.92), so the new seeds did not move the stem-based optimum; they changed which points are on the front.

## Candidates (`scratch/axes/candidates2/`, audio never in git)

One balanced base and four variants, each differing on one axis by at least the step (notes 0.15, timbre 2 dB, space 0.6, level 3 dB; other axes within a quarter of a step, widened to one step when needed). Stereo wavs at the original's RMS; `report.json` has every number. Stem: rt60 0.92 s, side above 1 kHz -7.2 dB, L/R correlation 0.53.

| id | notes | timbre dB | space | level dB | rt60 / side dB / corr | F1 exact / octave | held-out mean notes, timbre, space, level | single-note target dB (good) |
|---|---|---|---|---|---|---|---|---|
| base | 0.60 | 4.51 | 0.42 | 0.44 | 0.88 / -5.5 / 0.54 | 0.60 / 0.60 | 0.74, 4.8, 0.37, 2.6 | 14.5 |
| notes-step | 0.78 | 5.46 | 0.49 | 0.79 | 0.92 / -5.3 / 0.50 | 0.50 / 0.53 | 0.83, 5.7, 0.71, 3.0 | 10.9 |
| timbre-step | 0.63 | 7.60 | 0.56 | 0.18 | 1.01 / -5.1 / 0.51 | 0.35 / 0.44 | 0.77, 7.2, 0.81, 2.0 | 14.0 |
| space-step | 0.62 | 4.42 | 1.02 | 0.01 | 1.10 / -4.8 / 0.58 | 0.58 / 0.62 | 0.76, 4.3, 1.66, 1.9 | 14.3 |
| level-step | 0.57 | 4.92 | 0.52 | 3.69 | 0.99 / -5.0 / 0.52 | 0.55 / 0.60 | 0.74, 5.1, 0.81, 1.7 | 15.1 |

Readings (numbers only, no ears):

- The one-axis steps are not clean: the notes-step moves timbre by 0.95 dB and the timbre-step moves notes by 0.03, level by 0.26; they stay within one step, not a quarter. Rate them as "differs mostly on X".
- The in-search notes score does not track the basic-pitch F1 (notes-step: worse notes, F1 0.50; base: 0.60); treat both as weak.
- Space is now close to the stem in all five (rt60 0.9 to 1.1 s against 0.92, side -5 dB against -7.2, correlation 0.5 to 0.6 against 0.53) (the stereo terms are in the space score). The space-step differs by 0.6 on the combined score, mainly rt60 1.1 s and a worse held-out space (1.66).
- Held-out windows 1 to 3 (stem-driven candidates, voice not refitted; the dry-fit voice is validated on held-out pitches only): timbre holds (4.3 to 7.2 dB against 4.4 to 7.6 on the fit window); notes worsen by about 0.15; level drifts 1.7 to 3.0 dB because the gain is set against window 0's anchor RMS.
- Distance to the single-note targets stays 11 to 15 dB for every stem-driven candidate against 7.2 for the dry-fit voice.

## Notes on the extra scope (M30 brief additions)

- Averaged timbre targets (`scratch/targets/v1`, grade good first, weak reported separately, t0 window excluded): drive the dry fit (stage 1) and are a reporting column for the axes candidates (`axes/targets.py`, provenance recorded), not inside the axes loss.
- Presets: the 128 FM1 factory voices are decoded (see above) and seed the search and the dry fit.
- Dry-voice partial fit: done (stage 1 above), validated on held-out pitches and on held-out windows 1 to 3.
- Octave ambiguity: the notes proxy uses chroma (octave-invariant); the F1 reports an octave-tolerant column. V7 Hands and Low are triggers, so they are not in the pitch score; the stem transcription is the reference.
- Not checked: a listening test. The one-axis steps are assumed audible.
