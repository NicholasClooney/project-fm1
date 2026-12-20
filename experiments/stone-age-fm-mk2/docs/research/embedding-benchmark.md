# Embedding benchmark

Summary: do CLAP, MERT and simple spectral distances to the original predict the user's ratings better than the STFT baseline? On all 42 rated candidates of rounds 0 to 5, **pooled over rounds nothing is strong, and the STFT baseline is weak (rho -0.24)**; inside a round the baseline even flips sign in rounds 3 and 4 (the harsh bright voices are spectrally close but rated 1). **MERT mean-pooled at layer 8 is the best (pooled -0.44, per round -0.50 to -0.80, right sign in every round)** and also wins a leave-one-round-out layer pick (mean -0.66). CLAP is no better than chance. n is small and the layer was chosen among 28 MERT variants (13 layers x 2 poolings, plus 2 layer averages), so treat MERT as a lead to confirm, not a finding. Code: `embed/` (`python -m embed.benchmark`); setup and weights: [toolchain.md](../technical/toolchain.md).

## Setup

- Items: every rated candidate in rounds 0 (12), 1 (4), 3 (9), 4 (8), 5 (9); round 2 has no results. 42 in all. Each is compared with its own round's original window. Rating scale 1 to 5.
- Metric = distance of the candidate to the original, lower is closer. Score = Spearman rho between distance and rating; **negative is good**. Pooled rho uses all 42 with a bootstrap 95% interval over items (2000 resamples). Per-round rho is within one round; "mean-round" averages the rounds with at least 8 items (0, 3, 4, 5).
- Signal metrics (22.05 kHz mono, pure numpy/scipy): `stft_sc` (multi-resolution spectral convergence, the baseline from [ear-model.md](ear-model.md)), `stft_logmag`, `mel_l1` (64-band log-mel L1), `mfcc_l2` (MFCC 1 to 19 frame distance), `chroma_cos` (1 minus energy-weighted pitch-class cosine).
- CLAP `larger_clap_music`: cosine distance of the 512-d audio embedding (48 kHz, 10 s padded window).
- MERT-v1-95M: 24 kHz, 13 hidden states (encoder input and 12 layers). `mert_mean_Lk`: cosine distance of the time-averaged layer k. `mert_frame_Lk`: mean frame-wise cosine distance of layer k. `_all`: average over the 13 layers.
- Not tried: the htdemucs encoder (installed in the demucs venv); a fitted combination (the ridge ear model is covered in [ear-model.md](ear-model.md)).

## Results (Spearman of distance vs rating)

| metric | pooled (n=42) | 95% interval | r0 (12) | r1 (4) | r3 (9) | r4 (8) | r5 (9) |
|---|---|---|---|---|---|---|---|
| **mert_mean_L8** | **-0.44** | -0.66 to -0.16 | -0.80 | -0.77 | -0.78 | -0.50 | -0.55 |
| mert_mean_L10 | -0.41 | -0.64 to -0.10 | -0.84 | -0.77 | -0.82 | -0.22 | -0.55 |
| mert_frame_L0 | -0.35 | -0.59 to -0.03 | -0.84 | -0.77 | -0.87 | -0.24 | -0.55 |
| mert_frame_all | -0.24 | -0.51 to +0.08 | -0.73 | -0.77 | -0.55 | +0.05 | -0.55 |
| mert_mean_all | -0.21 | -0.51 to +0.14 | -0.78 | -0.77 | +0.50 | +0.36 | -0.55 |
| **stft_sc (baseline)** | -0.24 | -0.54 to +0.12 | -0.82 | -0.77 | **+0.70** | **+0.59** | -0.55 |
| mfcc_l2 | -0.17 | -0.47 to +0.20 | -0.84 | -0.77 | +0.78 | +0.43 | -0.55 |
| chroma_cos | -0.15 | -0.48 to +0.23 | -0.80 | -0.77 | +0.84 | +0.93 | -0.55 |
| mel_l1 | -0.09 | -0.42 to +0.29 | -0.84 | -0.77 | +0.72 | +0.66 | -0.14 |
| clap | -0.07 | -0.39 to +0.28 | -0.92 | -0.77 | +0.73 | +0.55 | -0.41 |
| stft_logmag | -0.04 | -0.42 to +0.35 | -0.80 | -0.77 | +0.87 | +0.93 | -0.55 |

All rows are in `scratch/embed/benchmark.json` (gitignored); the full list of 13 layers by two poolings plus the two layer averages prints from `python -m embed.benchmark`.

Honest layer choice: for each held-out round the layer with the best pooled rho on the other rounds is used on it. mert_mean picks L8 every time: r0 -0.80, r3 -0.78, r4 -0.50, r5 -0.55, mean **-0.66**. mert_frame picks L0 (r3 -0.87, r4 -0.24, r5 -0.55 and r0 -0.75 with L8), mean -0.60.

## Reading

- **Rounds 3 and 4 are where every spectral metric fails.** Their worst candidates (the searched bright voice, rated 1, "harsh") match the original's spectrum and notes well, so STFT, mel, MFCC, chroma and CLAP all call them close: rho +0.55 to +0.93. The user hears harshness, which a spectral distance rewards when it is the louder, brighter thing the original also has. Only MERT variants keep the right sign in both rounds (11 of the 28: mean-pooled L7 to L10 and frame-wise L0 to L2 and L6 to L9), and mostly weakly: r4 is -0.07 to -0.31 except the mean-pooled L8 at -0.50; r3 runs -0.47 to -0.87.
- The rounds that look good for every metric (r0, r1) are the ones with large differences, like broken candidates against decent ones. Any metric can order those.
- **Round 5 carries almost no information:** eight candidates tied at 3 and one at 1. Its -0.55 is only r5-09, the synthetic anchor, being farther away than the rest. See [round5-ratings.md](round5-ratings.md). Rating ties make a Spearman of this round mostly a one-point test.
- **Pooled rho mixes rounds that have different originals and different rating habits** (the same r4-08 recipe rated 4 in round 4 and 3 in round 5), which is part of why pooled values are low.
- **CLAP is the wrong tool here.** It is trained to match audio to text, so it is nearly blind to the differences between two FM renderings of the same tune (it mostly encodes "this is a synth lead").
- **MERT lead, with caveats.** 28 MERT variants were tried and the best was reported, so the pooled -0.44 is optimistic; the leave-one-round-out pick (-0.66 mean over four rounds) is the fairer number, but each round has 8 to 12 items and r5 is one point. The interval for L8 excludes zero (-0.66 to -0.16), while the baseline's does not (-0.54 to +0.12).

## Use

- If a learned distance is wanted for pruning search output, try MERT-v1-95M layer 8, mean-pooled, cosine distance, next to the ear model; do not gate on it. MERT's licence is research only ([toolchain.md](../technical/toolchain.md)).
- Do not rank candidates by STFT distance alone when candidates differ in voice brightness: it points the wrong way in rounds 3 and 4.
- Before trusting any metric again, collect ratings that are not tied: a forced ranking or A/B of audibly different candidates (see round 5).
- To rerun: extract the vectors in the embed venv (`embed.extract clap`, `embed.extract mert`), then `python -m embed.benchmark`. Tests: `scratch/tools/embed-venv/bin/python -m unittest embed.test_embed`.

## Check against the timbre targets

Cheap check, [timbre-targets.md](../technical/timbre-targets.md): can MERT L8 tell the held-out t0 notes from random t0 positions using an averaged target? AUC 0.50 (STFT 0.50, mel 0.52, MFCC 0.48, chroma 0.53), so no metric separates them there; inconclusive for MERT, because the targets are a cross-track consensus and the negatives are slices of the same dense mix. It neither supports nor contradicts the rating result above.
