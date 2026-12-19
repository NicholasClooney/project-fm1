# M23-1 single-hit resynthesis models

Summary: five independent parametric models (modal, additive, FM, noise plus resonators, hybrid) were fitted to the first hit of `sabgm_t0` (Part A's `hit1_raw_stereo_extracted.wav`, 130 ms), four versions each, 20 renders in total. Nothing here is judged good yet: the numbers below only show which renders are measurably close, and the user's ears decide. The renders wait in `scratch/m23-1-out/synth/` and are held until the lead says to play them.

## What was fitted (hypotheses from Part A, checked here)

- A sub sine near 62 Hz that rises slightly (59 to 64 Hz), starts at about 4 ms and fades by about 100 ms.
- A strike at about 14 to 16 ms: inharmonic partials near 279, 430, 589, 864, 1464, 1827, 2083, 3286 Hz decaying in 20 to 100 ms (lower partials ring longest), plus a broadband click that is gone in about 12 ms above 6 kHz.
- The click is panned right (L/R rms 0.34); the sub is centred. Each model renders a `low` and a `high` branch and pans them that way.

## Models

| Model | Idea | Params |
| --- | --- | --- |
| modal | sub plus 11 decaying modes, each with frequency, level, decay and start | 51 |
| additive | 8 gliding partials with 4-point dB envelopes plus a dense high comb | 59 |
| fm | sub FM pair plus three 2-operator pairs with decaying index (body, bright, air) | 32 |
| noise_res | one noise burst through 7 resonators, a highpassed noise click, a sub resonator | 44 |
| hybrid | sub, 4 modes, noise whose lowpass cutoff sweeps down, a body resonance | 43 |

Versions (`fit.py` VERSIONS) change the loss weights and the noise seed, so each sounds different on purpose: `balanced`, `punch` (early frames and highs weighted), `thump` (sub and lows weighted), `airy` (centroid and highs weighted). Fit is differential evolution on a blend of multi-resolution log-spectra, band envelopes and centroid. The blend only steers the search; its value is not comparable between versions.

## Independence

`models.py` imports only numpy and scipy and renders from parameter JSON (`params/`, a few dozen numbers each). No samples, spectral reconstruction, per-frame tables or residual replay. A test checks the imports. The reference is read only by `fit.py` and `render.py` for scoring and loudness matching (K-weighted LUFS, via `tools/m23_1/blind/loudness.py`). Noise is seeded white noise, so renders are deterministic.

## Metrics (reported separately, in `metrics.json`)

Mean abs log-spectrum error at 128/256/512 FFT, per-band envelope error (7 bands), centroid error in octaves, sub pitch, onset, per-band 20 dB fall time, RMS and crest difference, and a >300 Hz waveform cross-correlation as a copy check.

| render | stft dB | band dB | centroid oct | sub Hz | onset ms | rms/crest dB | xcorr >300 Hz |
| --- | --- | --- | --- | --- | --- | --- | --- |
| additive-airy | 6.4 | 3.6 | 0.16 | 64 | 11 | -0.1/-0.8 | 0.26 |
| additive-balanced | 5.1 | 2.8 | 0.17 | 64 | 9 | +0.1/-1.0 | 0.52 |
| additive-punch | 5.5 | 2.6 | 0.23 | 64 | 7 | +0.1/+0.7 | 0.58 |
| additive-thump | 5.0 | 2.9 | 0.18 | 64 | 9 | +0.1/-0.2 | 0.68 |
| fm-airy | 6.7 | 3.4 | 0.20 | 64 | 15 | +0.4/-3.0 | 0.12 |
| fm-balanced | 5.8 | 2.5 | 0.19 | 66 | 10 | +0.1/-2.2 | 0.18 |
| fm-punch | 6.3 | 3.8 | 0.20 | 64 | 9 | +0.3/-3.0 | 0.17 |
| fm-thump | 6.0 | 2.8 | 0.21 | 63 | 8 | +0.2/-2.6 | 0.23 |
| hybrid-airy | 4.9 | 4.2 | 0.14 | 64 | 9 | -2.9/+3.5 | 0.38 |
| hybrid-balanced | 4.2 | 2.9 | 0.17 | 64 | 9 | -0.3/+1.1 | 0.51 |
| hybrid-punch | 4.8 | 2.8 | 0.12 | 63 | 9 | +0.1/-1.8 | 0.39 |
| hybrid-thump | 4.5 | 2.9 | 0.14 | 63 | 8 | +0.0/-1.1 | 0.49 |
| modal-airy | 6.7 | 2.7 | 0.17 | 64 | 9 | +0.0/-1.0 | 0.39 |
| modal-balanced | 6.1 | 2.1 | 0.12 | 62 | 9 | +0.1/-1.2 | 0.59 |
| modal-punch | 6.1 | 1.9 | 0.22 | 64 | 9 | +0.1/+0.0 | 0.41 |
| modal-thump | 5.8 | 2.3 | 0.11 | 62 | 10 | -0.0/-0.4 | 0.44 |
| noise_res-airy | 5.3 | 3.3 | 0.13 | 63 | 8 | -0.1/-0.0 | 0.40 |
| noise_res-balanced | 5.0 | 3.6 | 0.13 | 63 | 13 | +0.1/+0.5 | 0.28 |
| noise_res-punch | 5.3 | 4.5 | 0.44 | 69 | 12 | -0.1/-0.1 | 0.38 |
| noise_res-thump | 4.7 | 3.6 | 0.17 | 64 | 9 | +0.1/-1.4 | 0.42 |
Reference: sub 62.7 Hz, onset 7.8 ms, peak 48 ms.

## Reading the numbers (not a verdict)

- All 20 renders land within 1.5 dB RMS (except hybrid-airy, -2.9) and near 64 Hz in the sub, so the gross level and sub are reproduced.
- Spectral error stays 4 to 7 dB mean per bin whatever the model. Noise and inharmonic detail do not match bin by bin, so this is expected, and it says nothing about how it sounds.
- Lowest spectral error: hybrid. Lowest band envelope error: modal-punch and modal-balanced. Onset is off by 1 to 7 ms in most (`noise_res-balanced` 13, `fm-airy` 15, a late start). Crest factor of FM is 2 to 3 dB too low (softer attack).
- The cross-correlation above 300 Hz reaches 0.5 to 0.7 for additive and modal: they place partials at the reference frequencies, so some waveform agreement is natural; it is not a copy because the model has no reference data.
- Metrics disagree on ranking, which is why they are listed side by side. Only listening decides.

## Run

```
../../scratch/marinas-lab/venv/bin/python -m tools.m23_1.synth.fit modal balanced   # one fit, minutes
../../scratch/marinas-lab/venv/bin/python -m tools.m23_1.synth.render               # all renders, index, manifest
../../scratch/marinas-lab/venv/bin/python -m unittest tools.m23_1.synth.test_synth
```

Output: `scratch/m23-1-out/synth/` with `INDEX.md`, `manifest.json` (opaque ids `d-01`.. for the blind page, reference first), `key.json` (id to model; hide from the listener), `metrics.json`, `audio/` (`*_synthesized.wav`, `reference_extracted.wav`). Each file is padded with 0.5 s of silence so the page can loop it.

## Next

Hold for listening. Ears pick which model family to keep; then refit that family on more hits (velocity and pitch variants, Phase 5) and check the six replay copies of the hit for per-hit variation.
