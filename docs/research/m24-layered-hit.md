# M24 layered hit: decomposition, layer synth, renders

Summary: the opening hit of `sabgm_t0` is a percussion sample (about 100 ms, panned right) that splits into three layers by decay and spectrum (click, noise tail, body partials), plus a bass-voice tone under it that is **not** part of the percussion. All four are synthesized from small JSON files in `tools/m24/synth/params/`. The accent is per hit, not "second of each pair". Four renders of the opening plus a G+hybrid reference are in `scratch/m24-out/renders/`. Nothing here is judged by ear yet; metrics are listed only as facts.

Continues [m23-1-source-analysis.md](m23-1-source-analysis.md); plan in [m24-layered-hit-plan.md](m24-layered-hit-plan.md). Labels: `extracted` (cut from the recording), `separated` (filtered or fitted split of it), `synthesized` (rendered from parameters only).

## Run

All from the repo root or a worktree, marinas venv unless noted (outputs in `scratch/m24-out/`, git-ignored):

```sh
python -m tools.m24.analysis.evidence      # numbers -> analysis/evidence.json
python -m tools.m24.analysis.accent        # per-hit gains -> synth/params/accent.json
python -m tools.m24.synth.fit              # layer params from the first hit -> synth/params/*.json
python -m tools.m24.render                 # renders/ and layers/
python -m tools.m24.compare                # single-hit spectral distances
python -m unittest tools.m24.test_m24      # tests, no data needed
scratch/m23-1-out/venv-plot/bin/python -m tools.m24.analysis.plots   # plots/ (needs matplotlib)
```

Times: track time unless noted; the Marinas clip starts 0.089 s into the track (clip time = track time - 0.089). The 7 hits in the clip are at clip 1.768, 2.377, 4.218, 4.825, 6.666, 7.274, 9.115 s (track 1.855, 2.463, 4.304, 4.911, 6.753, 7.361, 9.203 s; the hit at track 0.014 s lies before the clip and is the clean one used for the fit). G's woodblock knocks sit within 3 ms of these.

## Layers of the clean first hit (`extracted`/`separated` evidence)

Plots: `scratch/m24-out/analysis/plots/01` to `06`.

| layer | evidence | role |
| --- | --- | --- |
| click | broadband (to 10 kHz) burst at the click onset (16.5 ms into the file); the 4 to 10 kHz band falls about 13 dB in 2 ms; the 1.5 to 4 kHz band falls about 1.7 dB/ms over the first 18 ms | transient |
| noise tail | band tracks above the partials decay on their own slower scale (about 10 to 20 ms per node), strongest in 350 to 1500 Hz; plus a low-mid burst (250 to 500 Hz, flat across the band, about 15 dB above the later bass harmonics, gone by about 25 ms) that is noise, not a tone | body air, knock |
| body | steady partials at 590, 885 (a fifth above), 820, 1037, 1143, 1412, 1702 Hz; 590 and 885 hold within 6 dB for 40 ms, then fall about 0.35 to 0.4 dB/ms; higher ones fall faster. All in the right channel about 15 dB above the left | resonance, the pitched part |
| sub | tone at 63.5 Hz (hit 1), amplitude -9 dBFS, rises over about 45 ms, holds, ends near 100 ms; second harmonic about 30 dB down. **Centred, and not part of the percussion** (next section) | bass voice |

Notes: the partials are only roughly harmonic. A fundamental search over the peaks above 500 Hz gives f0 = 115 Hz with errors up to 4 %, which is no better than chance with seven partials; call the body a resonance cluster with a 590/885 fifth, not a pitched tone. Everything above 300 Hz ends together at about 100 ms after the click (the 590 and 887 Hz envelopes sit 12 dB below their 60 ms level by 92 to 94 ms), so the layers share one end gate. The 8-bit quantisation floor of the source (about -55 dB, flat) is not synthesized: it belongs to the recording, not to the hit.

### Percussion vs bass (separated carefully)

1. **Pitch changes, click does not.** Under the 8 click replays the bass tone alternates 63.5, 87.0, 64.0, 86.5, 64.0, 87.0, 64.0, 88.0 Hz (a different note every hit; level -9 or -11.5 dB), while the click band gains stay within 0 to -8 dB for other reasons (below).
2. **A cleaner copy without bass.** `sabgm_t1` has the same click sample at 23 template matches (ncc 0.73 to 0.92). Below 150 Hz those windows read -55 to -48 dB at 9 of them (no bass playing) and -31 to -15 dB at the others, while the click band stays -33 to -23 dB throughout. So the click sample has no sub of its own. (`04-bass-vs-percussion.png`.)
3. **Timing.** The bass note starts about 12 ms before the click onset and has a slow rise, so it is its own event.
4. G already plays its own bass at the same pitches at every one of these hits, at about the original's level (G sub amplitude -6.3 to -6.8 dB before loudness matching, original -8.6 to -12.2). That is why the baseline hybrid dropped the sub.

So the sub layer here is the bass voice, not a missing percussion layer. It is kept as a layer to test whether reinforcing the bass at the hit changes the impression.

## Accent across the 7 hits (`params/accent.json`, measured)

Least-squares gain of each hit against hit 1, per band, right channel (dB; first four are clip order after hit 1):

| clip s | 1.768 | 2.377 | 4.218 | 4.825 | 6.666 | 7.274 | 9.115 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 250 to 700 Hz | -1.4 | -0.1 | -0.5 | -7.7 | -1.3 | -8.2 | -5.0 |
| 700 to 1500 | +0.2 | -0.1 | -0.4 | -7.8 | -1.8 | -8.1 | -6.6 |
| 1.5 to 4 kHz | -1.6 | -0.4 | -0.7 | -8.3 | -2.4 | -8.2 | -5.3 |
| 4 to 10 kHz | -3.0 | -1.8 | -2.9 | -9.0 | -4.3 | -8.7 | -5.7 |
| ncc vs hit 1 (700 to 1500) | 0.97 | 0.97 | 0.95 | 0.94 | 0.92 | 0.96 | 0.74 |

- The "second of each pair about 6 dB quieter" rule only half holds: pair 1 (1.768, 2.377) is not accented at all; pairs 2 and 3 have a second hit 8 dB down (4.825, 7.274); 9.115 sits 5 to 7 dB down with no partner in the clip. The accent is a loop-pass effect, not a fixed pair rule.
- A quiet hit is a copy of the same sample with about -8 dB in all bands and the air band 1 dB further down; decay rates per band agree within 0.25 dB/ms. So it is a gain (plus a small tilt), not a different sample.
- The sub follows the note: 64 Hz hits are 2.5 to 3 dB above the 87 Hz hits.
- Why 9.115 fits worse: ncc 0.74 against 0.92 to 0.97 for the rest. After the best gain is removed the residual is only 2.9 dB below the hit (others 7.6 to 13.7 dB), and the 3 to 10 kHz part of the residual is 8.3 dB above the hit's own (others -5.3 to +3.1). The 3 to 10 kHz band also stays 5 to 6 dB higher from 25 to 100 ms after this hit than after the clean ones, and the first hit of each earlier pair (1.768, 4.218, 6.666) shows the same effect smaller. So another bright decaying voice sits under 9.1 (the earlier NMF component with a 5 kHz centroid that starts after 5 s is the candidate; the 9 s stems stop before 9.2 s, so this was not tested). Hypothesis, not tested by listening.

## Layer synth

`tools/m24/synth/layers.py` renders from numbers only (a test checks it imports no audio reader). Time zero is the click onset (25 % point of the above-300 Hz envelope).

| file | model | size |
| --- | --- | --- |
| `click.json` | seeded noise split into log-spaced bands from 2.2 to 9 kHz, each with level and a decay (4.5 ms) | 5 bands |
| `noise.json` | the same for 350 Hz to 9 kHz, own decay per band (9 to 59 ms), end gate at 100 ms | 9 bands |
| `body.json` | 7 partials: frequency, level, decay, stretch, phase; end gate at 100 ms | 7 modes |
| `sub.json` | gliding sine (60 to 67 Hz) under a rise/hold/fall gate, second harmonic | 11 numbers |
| `accent.json` | per hit and layer dB gains and the sub frequency | 7 hits |
| `stack.json` | layers and trims of each render version | 4 versions |

`synth/fit.py` fills the first four from the extracted first hit (waveform fit for the sub, heterodyne tracks for the body, a two-exponential fit of band rms tracks for click and noise); `fit-report.json` keeps its errors (sub waveform rms error 25 %, band-track log error 0.38). Edit the JSON by hand to change a layer; rerun `render`. No samples, spectral frames or residuals are played back.

Single-hit distances to the extracted first hit (`compare.py`, mono, 130 ms; stft dB at 128/256/512; these say nothing about how it sounds):

| variant | stft dB | note |
| --- | --- | --- |
| click+body | 5.8 / 6.3 / 6.5 | |
| click+noise+body | 5.0 / 5.2 / 5.3 | |
| click+noise+body+sub | 4.0 / 4.3 / 4.5 | |
| hybrid-balanced, high branch only | 5.0 / 5.0 / 5.1 | the existing baseline |
| hybrid-balanced with its sub | 4.3 / 4.3 / 4.4 | |

The layer stack is about level with the hybrid on this metric and clearly worse above 3 kHz band by band (the source's 8-bit noise floor is not reproduced), better nowhere that matters until heard.

## Renders (`scratch/m24-out/renders/`, mono 44.1 kHz, cut at 9.70 s, 10 ms fade, K-weighted loudness equal to the original, -16.63 LUFS)

Same scaffolding as blind test 3: G with its 7 woodblock click notes removed and the replacement added before G's soft clip, one common lag (21 samples). Level rule: one scale puts the mean 300 Hz-highpassed rms of the click+noise+body stack on that of the removed knocks, used by every version times G's velocity ratio per hit; the accent version uses the measured gains renormalised to the same mean power.

| file | content |
| --- | --- |
| `original.wav`, `g.wav` | the clip and G, as in blind test 3 |
| `ghybrid.wav` | G + hybrid-balanced click, no sub (identical recipe to blind test 3; rms difference to G -19.3 dB) |
| `m24-v1-click-body.wav` | click + body (-19.7 dB vs G) |
| `m24-v2-click-body-sub.wav` | + sub, pitch per hit (64 or 87 Hz) at -6 dB trim (-15.9 dB) |
| `m24-v3-full-stack.wav` | click + noise + body + sub (-15.3 dB) |
| `m24-v4-full-stack-accent.wav` | v3 with the measured per-hit gains (-14.1 dB) |

Layers of one hit, soloed and stacked (`synthesized`): `scratch/m24-out/layers/layer-*_synthesized.wav`.

Caveats for the listener side: the sub adds to G's own bass at the same pitch (hence the -6 dB trim, an editable choice in `stack.json`, not a measurement); v1 to v3 add layers at fixed levels so they also get a little louder before loudness matching; G+hybrid is shown at the same level rule. Layer levels and decays come from one hit, one recording, 8-bit, partly under a bass tone, so the click/noise split (a fast and a slow exponential) is a modelling choice rather than something the recording proves.
