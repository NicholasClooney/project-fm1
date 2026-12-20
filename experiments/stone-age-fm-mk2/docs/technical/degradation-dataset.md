# Degradation dataset (M30 part A)

Summary: `degrade/` damages the original t0 window and the synthetic anchor on one known axis at a known severity, 13,802 stereo clips at 44,100 Hz, and trains one ridge "distance head" per axis on the clip-versus-reference features. Heads rank damage; they do not say what is good, only the user's ears do.

## Clips

- Sources: `original` is the t0 window (sample 647868 at 22,050 Hz, so 1,295,736 at 44,100 Hz, 215,958 frames) cut from the native stereo track `scratch/stoneage/sabgm_t0.wav`. `synthetic` is `synthetic-anchor.wav`, which is **mono 22,050 Hz**: it is upsampled and copied to both channels, so it has no stereo content and no `width` clips. A real stereo anchor needs the anchor builder (`candidates/synth_drums_bass.py`) to render stereo at 44,100 Hz; that is not done here.
- Axes, variants and the six levels (mild to severe), severity = level index / 6:

| axis | what | variants | levels |
|---|---|---|---|
| `wrong_notes` | N notes played wrong: the stretch under a cleaned note is resampled 1 to 3 semitones (`shift`), or two notes trade stretches (`swap`) | shift, swap | 1, 2, 4, 8, 16, 32 notes |
| `muddy` | low-mid boost at 200 to 350 Hz | eq | 2, 4, 6, 9, 12, 15 dB |
| `harsh` | 2.5 to 4 kHz boost (`eq`), or saturated high band added (`excite`, a stand-in for FM brightness) | eq, excite | 2 to 15 dB |
| `thin` | high-pass (`lowcut`) or band-pass fc to 10 fc (`narrow`) | lowcut, narrow | 100, 160, 250, 400, 600, 900 Hz |
| `dry` | shorter tail: a fast follower over a slow one gates the ring-out | tail | release 400 to 25 ms |
| `level` | whole clip louder or quieter, random sign | gain | 1.5, 3, 6, 9, 12, 18 dB |
| `timing` | every segment between note onsets shifted by N(0, s) with a 5 ms crossfade | jitter | s = 5, 10, 20, 35, 55, 80 ms |
| `width` | side channel (L-R)/2 scaled | side | 0.8, 0.6, 0.4, 0.2, 0.1, 0 (lost) |
| `pan` | L/R balance moved by a dB amount toward a random side | balance | 1, 2, 3, 5, 8, 12 dB |

- 100 seeds per (source, axis, variant, level) plus one clean clip per source. The seed fixes every random choice (the id hashes to the generator), so a clip can always be re-rendered. Every clip except `level` is scaled to the source RMS, so only `level` moves loudness; clips are clipped to [-1, 1].
- Notes for `wrong_notes` and `timing` come from the cleaned `other` notes of t0 (`scratch/m28-1-c/.../cleaned/sabgm_t0/other-5de09ce40dd2.json`, 247 notes).
- Limits: the damage is applied to the whole mix, not to one voice (a "wrong" note also bends the drums under it). `dry` is a gate, not a real shorter reverb: the audio has no dry stem to re-reverb. `harsh excite` is not FM brightness. Mono operators run per channel with the same seed, so both channels get the same notes and the same jitter.

## Features and heads

`degrade/features.py`: 33 numbers per clip against its own undamaged reference, all 0 when equal (dB or log ratios): the 7 `tools/ear_model.py` features on the mid channel at 22,050 Hz, 10 band energy differences (50 Hz to 10.5 kHz), total level, tail depth, per-frame log-spectral distance (median, 90th percentile, max), frame chroma cosine (10th percentile, mean), onset lag (mean abs, std, flux correlation), and 6 stereo ones (side to mid dB, L/R balance dB, L-R correlation, side to mid in three bands).

`degrade/heads.py`: per axis a ridge on `[z, |z|]` of the standardised features, target = severity for clips of that axis, 0 for clean clips and other axes; alpha chosen on held-out seeds, z clipped to +-8 (a mono source has no stereo spread and would otherwise blow up).

## Held-out numbers

Spearman is the head's output against severity over its own axis; AUC is its own axis against everything else. "Axis accuracy" is how often the head with the largest output is the right axis.

| split | axis accuracy |
|---|---|
| train seeds 0-69, test seeds 70-99 (both sources) | 0.995 |
| train `synthetic`, test `original` | 0.83 |
| train `original`, test `synthetic` | 0.49 |

Unseen seeds: every head has AUC 1.00 (timing 0.997); Spearman is 0.92 to 1.00 except `wrong_notes` at 0.61 (it finds wrong notes but orders 1 to 32 of them poorly, since a handful already saturates the spectral distances). Across sources the heads do not transfer well: trained on the original they overshoot on the synthetic anchor (MAE 0.2 to 0.5, `dry` AUC 0.58, `pan` fails because the anchor has no stereo image), the other way round is better (Spearman 0.63 to 1.00). Reading: the heads read the damage, but the severity scale is source specific, so use them to rank clips of one source, and retrain with a real stereo anchor before trusting them on synthetic candidates. These are distances on controlled damage, not predictions of the user's ratings.

## Run

```sh
nohup uv run python -m degrade.dataset build --seeds 100 --workers 6 > scratch/degrade/build.log 2>&1 &   # about 5 min, resumes
uv run python -m degrade.heads train      # scratch/degrade/heads.json
uv run python -m degrade.heads report     # scratch/degrade/report.json, the table above
uv run python -m unittest degrade.test_degrade
```

Outputs under `scratch/degrade/` (gitignored): `features.jsonl` (one row per clip: id, axis, variant, level, seed, severity, features), `audio/` (stereo wavs of seed 0, 140 clips, 115 MB), `heads.json`, `report.json`. Use `heads.score(heads.load(path), features.compute(features.Reference(x), clip))` for the per-axis severity of any stereo clip at 44,100 Hz against its reference. The stereo decode helper of part C (`axes/stereo.py`, 22,050 Hz) had not landed on `m30-eval` when this was written, so the native window is read directly here.
