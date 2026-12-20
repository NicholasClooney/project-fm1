# Synthetic anchor (FM drums and bass)

Summary: `candidates/synth_drums_bass.py` fits emu FM voices to the Demucs `drums` and `bass` stems of the t0 window and rebuilds the anchor c06 (Mix7 without Air) with the sample `Hands` and `Low` parts replaced. No source sample plays for drums or bass. The `Dry` part is still the V7 sample part, so the clip is not fully synthetic yet. The fit is close to, but not better than, the sample parts.

## Method

- Drums: hits come from spectral-flux onsets on the stem (38 hits). They split by centroid into low (under 350 Hz, 6 hits, "kick"), mid (to 900 Hz, 21, "snare") and high (11, "hat"); the stem is tonal low percussion, so these names mean low, mid and bright. One 6-operator voice per class (algorithm, feedback, ratio or fixed frequency, per-operator envelope, pitch EG sweep, key). The loss compares the rendered hit with the class's mean template: level and band spectrum in four time slices. In the final track each hit plays its class voice with gain from the stem's 80 ms RMS.
- Bass: the cleaned bass notes of the window (m28-1-c, 8 notes) play one voice (algorithm, feedback, ratios 0 to 8, envelopes, note-length scale). The loss is `search.Scorer` (band spectra at four sizes, onset correlation, chroma) with bands from 30 Hz.
- Search: seeded random sampling, then a (mu+lambda) evolution strategy, one process per target (4 total), 12 minutes each, cached in `scratch/synth_db/<target>.jsonl` by parameter hash, so reruns resume.

```sh
nohup uv run python -m candidates.synth_drums_bass search --target kick --minutes 12 > scratch/synth_db/kick.log 2>&1 &   # also snare, hat, bass
uv run python -m candidates.synth_drums_bass build      # scratch/synthetic-anchor/
uv run python -m unittest candidates.test_synth_drums_bass
```

Output: `synthetic-anchor.wav` (Dry sample + FM drums + FM bass, same combined level as the sample groove), `synth-drums.wav`, `synth-bass.wav`, `synthetic-anchor.params.json` (voice parameters and losses). Inputs are read from the sibling worktrees' scratch (stems in m28-a, cleaned notes and V7 in m28-1-c); edit the path constants at the top of the module if they move.

## Loss numbers (lower is closer, distances only)

| comparison | loss | lsd dB | onset corr | chroma |
|---|---|---|---|---|
| FM drums vs drums stem | 2.089 | 14.2 | 0.70 | 0.63 |
| sample Hands vs drums stem | 1.786 | 11.3 | 0.69 | 0.65 |
| FM bass vs bass stem | 1.416 | 6.3 | 0.46 | 0.76 |
| sample Low vs bass stem | 1.293 | 6.1 | 0.52 | 0.80 |
| c06 vs original window | 0.872 | 6.1 | 0.84 | 0.89 |
| synthetic anchor vs original window | 1.393 | 8.7 | 0.74 | 0.73 |

Per-class hit losses: kick 1.519, snare 1.310, hat 1.456. Reading: the onset correlation of the FM drums matches the sample part, the spectrum does not (14 dB against 11 dB). Bass is within 0.12 of the sample part. The whole mix is worse than c06 by 0.52, mostly the drum spectrum. Demucs stems hold bleed, so the stems are a ranking target, not ground truth.

## Limits and next steps

- `Dry` is not replaced. An FM Dry fit against the `other` stem is the missing step for a fully synthetic anchor.
- Hit classes use one voice and velocity-free gain; per-hit timbre variation is not modelled.
- Hit onsets are detected, not transcribed; a missed or false onset goes straight into the track.
