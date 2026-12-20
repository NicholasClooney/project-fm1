# Timbre targets

Summary: averaged single notes (stereo, 22.05 kHz) for MIDI pitches 55 to 88, built from repeated onsets across the 26 tracks instead of the bleed-heavy Demucs `other` stem. Each track counts once, the t0 validation window is never used, and a coherence mask removes what the sources do not share. **First cut: 8 pitches are `good` (clean pitched note from at least 4 tracks), 17 `weak`, 9 `none`. The targets are a cross-track consensus, and they do not find t0's own held-out notes better than chance with any metric (AUC about 0.5, below), so do not treat them as t0's Air voice without listening.** Code: `targets/`; tests `uv run python -m unittest targets.test_targets`. Output (gitignored): `scratch/targets/v1/` (all tracks) and `scratch/targets/t0/` (t0 loops only).

## Output format

`note<MIDI>.wav`: stereo, 22050 Hz, float32, 0.6 s, peak-normalised to 0.5 (the level means nothing; it is a timbre target). The note starts 10 ms before the aligned onset. `index.json`: `sample_rate`, `channels`, `length_s`, and per pitch `status` (ok or low-support), `grade` (good, weak, none), `tracks`, `members`, `candidates`, `f0_check`, `coherence_0_4k`, `null_p95`, `validation`, and `sources[]` = `{track, onset_s, lag_samples, corr}` for every onset in the average. `provenance.md` is the same as a table. A `low-support` pitch still has a wav (a plain mean of what little matched); ignore it.

## Method

1. **Candidates.** Onsets of pitch p from the Demucs `other` stem MIDI of each track (`../stems/index.json`, basic-pitch). Guesses: tens of ms off, many false. Snippets are cut from the original stereo mix (`music/*.ogg`, 22050 Hz), 0.06 s before to 0.66 s after the guess.
2. **Align to the sample.** Mono snippets are locally whitened (the `bank/hunt.py` idea: band weight 1.7 to 9.1 kHz, divide by smoothed magnitude^0.54), then a 0.12 s attack window is slid over +-50 ms by normalised cross-correlation. The reference is the snippet that matches best in the most *other tracks* (a 0.6 s window or a within-track reference only finds one loop and no consensus), refined three times with the median template. A snippet is kept when its correlation passes max(0.3, the 95th percentile of the template against 80 random positions of the tracks). A track with one member needs 0.45.
3. **Average.** Each kept snippet is scaled to unit projection on the template, members of one track are averaged (20% trimmed mean), and the track averages are combined with **equal weight**. The combination is a complex STFT mean (512 window) times a soft coherence mask: coherence = |mean| / mean of magnitudes, 0 below 1.5/sqrt(T), 1 above 0.75. Stereo: alignment uses the mono sum, the same shift and mask logic runs per channel.
4. **Validation clips.** t0 samples 647868 to 647868+431912 (the 19.59 s window of the rounds) are never used, in any template.
5. `f0_check`: share of the 0.05 to 0.35 s spectrum within 4% of the first 8 harmonics of the note. Over 0.4 means a clean pitched note; near 0 means the average is not a note at that pitch (pitch error in the transcription, or a noisy match).

## Provenance (all tracks, v1)

`tracks used (onsets each)` lists the track ids without the `sabgm_` prefix. `onsets` counts the onsets in the average; `tracks` the tracks that contributed. `held-out t0 corr` is the median whitened correlation of the target with the same-pitch notes in the held-out t0 window, with the median for random positions in brackets.

| midi | grade | tracks | onsets | f0 check | coherence | held-out t0 corr (chance) | tracks used (onsets each) |
|---|---|---|---|---|---|---|---|
| 55 | weak | 3 | 53 | 0.647 | 0.696 | 0.13 (0.124), n=15 | t6:35, t7:10, t3:8 |
| 56 | none | 2 | 3 |  |  | none | d2:2, t4:1 |
| 57 | weak | 7 | 88 | 0.323 | 0.508 | none | t6:59, d1:7, f0:7, t8:7, t2:3, t4:3, t10:2 |
| 58 | good | 5 | 50 | 0.716 | 0.511 | 0.132 (0.103), n=24 | t4:25, d2:8, t3:7, d1:5, t7:5 |
| 59 | weak | 3 | 30 | 0.083 | 0.767 | none | b1:21, t1:5, f0:4 |
| 60 | weak | 5 | 71 | 0.168 | 0.553 | 0.138 (0.119), n=24 | t6:50, t7:9, t2:7, t3:3, f2:2 |
| 61 | none | 1 | 5 |  |  | none | b1:5 |
| 62 | good | 6 | 86 | 0.465 | 0.517 | 0.174 (0.116), n=15 | f0:39, d1:21, t2:18, b1:4, d2:2, t3:2 |
| 63 | none | 2 | 74 |  |  | none | d2:60, d1:14 |
| 64 | weak | 6 | 55 | 0.123 | 0.477 | 0.135 (0.089), n=17 | t4:16, t6:11, t9:9, t3:7, b1:6, f0:6 |
| 65 | weak | 3 | 29 | 0.228 | 0.661 | 0.106 (0.096), n=18 | t7:19, t4:8, t3:2 |
| 66 | none | 1 | 1 |  |  | none | f0:1 |
| 67 | weak | 9 | 68 | 0.352 | 0.432 | 0.121 (0.104), n=4 | d2:26, t4:17, t3:8, f0:6, t9:4, d1:3, b1:2, b2:1, t12:1 |
| 68 | none | 2 | 22 |  |  | none | t4:14, t7:8 |
| 69 | good | 7 | 72 | 0.427 | 0.466 | none | t9:39, b1:15, t6:11, d1:3, t3:2, b2:1, t7:1 |
| 70 | weak | 3 | 61 | 0.826 | 0.677 | 0.094 (0.074), n=6 | t7:28, t3:19, t4:14 |
| 71 | none | 1 | 2 |  |  | none | t5:2 |
| 72 | weak | 6 | 70 | 0.349 | 0.49 | 0.189 (0.145), n=7 | t4:24, b1:18, t6:16, t3:6, t12:3, t7:3 |
| 73 | none | 1 | 1 |  |  | none | t7:1 |
| 74 | weak | 7 | 28 | 0.357 | 0.531 | 0.222 (0.13), n=4 | d2:8, t2:8, f2:3, t7:3, f0:2, t0:2, t3:2 |
| 75 | weak | 7 | 44 | 0.394 | 0.475 | none | d2:18, t3:10, f1:6, d1:4, b1:3, t7:2, f0:1 |
| 76 | good | 7 | 81 | 0.742 | 0.465 | 0.197 (0.103), n=5 | f0:18, t3:14, t6:14, t4:12, t9:12, b2:6, t0:5 |
| 77 | good | 6 | 33 | 0.556 | 0.477 | 0.246 (0.139), n=6 | t0:12, t7:6, t4:5, f1:4, t3:4, d2:2 |
| 78 | none | 1 | 1 |  |  | none | b2:1 |
| 79 | weak | 9 | 96 | 0.226 | 0.43 | 0.233 (0.126), n=6 | b0:31, t4:22, t3:14, t7:9, d2:7, t6:7, t1:3, t12:2, b2:1 |
| 80 | weak | 6 | 35 | 0.055 | 0.545 | none | f0:20, t7:8, b2:2, b3:2, t1:2, t4:1 |
| 81 | weak | 11 | 42 | 0.37 | 0.417 | none | f0:8, b2:7, t6:6, t4:5, t1:4, d1:3, f1:3, t2:2, t9:2, t3:1, t7:1 |
| 82 | good | 4 | 68 | 0.518 | 0.676 | 0.306 (0.098), n=2 | b0:51, t3:8, t7:6, t4:3 |
| 83 | weak | 5 | 17 | 0.029 | 0.541 | none | b1:6, f0:4, t1:3, t6:3, d1:1 |
| 84 | good | 8 | 55 | 0.418 | 0.457 | 0.216 (0.125), n=2 | t6:22, t2:9, t3:8, t7:5, f1:4, b0:3, t4:3, b3:1 |
| 85 | none | 2 | 13 |  |  | none | b3:11, t7:2 |
| 86 | weak | 6 | 45 | 0.006 | 0.641 | none | t2:15, t6:11, t7:11, b2:3, f2:3, t1:2 |
| 87 | weak | 5 | 42 | 0.348 | 0.568 | none | t7:24, t3:13, b2:3, f1:1, t6:1 |
| 88 | good | 6 | 41 | 0.586 | 0.531 | none | b2:11, t2:11, t6:7, t0:6, t3:3, t7:3 |

## t0 loops only (`scratch/targets/t0/`)

The same pipeline on t0 outside the validation window, each onset an equal source. Sparse: transcription has few notes per pitch there. With two sources the coherence mask means little.

| midi | grade | tracks | onsets | f0 check | coherence | held-out t0 corr (chance) | tracks used (onsets each) |
|---|---|---|---|---|---|---|---|
| 74 | weak | 1 | 2 | 0.0 | 0.824 | 0.0 (0.0), n=4 | t0:2 |
| 76 | weak | 1 | 10 | 0.764 | 0.533 | 0.13 (0.107), n=5 | t0:10 |
| 77 | weak | 1 | 11 | 0.283 | 0.496 | 0.167 (0.123), n=6 | t0:11 |
| 79 | weak | 1 | 2 | 0.0 | 0.806 | 0.0 (0.0), n=6 | t0:2 |
| 88 | weak | 1 | 6 | 0.881 | 0.599 | none | t0:6 |

## Does a metric find the held-out notes with these targets?

`embed/target_check.py`: target to held-out same-pitch t0 notes against random positions in the window, AUC over `good` and `weak` pitches with at least 2 held-out notes (0.5 is chance, 1 is perfect), weighted by the number of notes: **MERT layer 8 0.50, STFT convergence 0.50, mel L1 0.52, MFCC 0.48, chroma 0.53**. Per pitch it swings from 0.0 to 1.0 on 2 to 24 notes. So neither the targets nor any metric separates t0's own notes from the rest of the t0 mix here. This does not show MERT is bad: the negatives are slices of a dense mix with the same loop, and the notes carry bleed. It does show these targets cannot yet serve as a check that a voice matches t0. Treat MERT L8 (see [embedding-benchmark.md](../research/embedding-benchmark.md)) as untested against them.

## Limits and next steps

- The instrument that repeats across tracks at pitch p need not be t0's. Many pitches pool 5 to 11 tracks that probably use different instruments; the correlation floor keeps one dominant cluster. Listen before trusting a pitch, especially `weak` ones (low `f0_check`: 59, 60, 64, 80, 83, 86).
- Onsets come from basic-pitch on the `other` stem, so octave errors and false notes enter; the correlation test removes most but not all.
- Phase coherence across tracks needs the same pitch to within a few cents; tuning differences shorten the coherent tail (the mask then drops it).
- Per-track equal weight means a track with 2 onsets weighs as much as one with 50. Raise the single-member threshold or require 2 members if targets look noisy.
- Not done: listening, a held-out test inside the tracks that contributed, other instruments such as the Dry hits.
