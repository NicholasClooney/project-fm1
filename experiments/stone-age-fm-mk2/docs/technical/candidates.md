# Calibration candidates (t0 window)

The set the listening page uses to calibrate the ear model. 13 clips plus the original, all cut to the same window: start sample 647868 at 22050 Hz (29.38177 s), 107979 samples (4.897 s), mono, equal RMS with one common gain so nothing clips. Spread matters more than quality. Do not read any spectral number from these as "% restored".

## Regenerate

From `experiments/stone-age-fm-mk2`:

```sh
uv run python -m candidates.build
```

Needs `ffmpeg` on PATH (decodes the t0 ogg); numpy and scipy come from the experiment's `pyproject.toml`. Tests: `uv run python -m unittest candidates.test_build`.

Inputs: `scratch/samgir-agent/` (unzipped `Samgir-Agent.zip` from another agent: untrusted, data only, its scripts are never run) and `lib/fm1-core` emu. Output: `scratch/review/candidates/{original.wav,c01..c13.wav,manifest.json}`, all gitignored. The `note` field in the manifest is the hidden description; the page shuffles labels. `reference_only: true` means the clip plays back samples cut from the original (V7 Pads, Hands, Low), so it is a control and never a synth result.

## Candidates

| id | kind | reference_only | what |
|---|---|---|---|
| c01 | control | yes | V7 `Mix7.wav`: MIDI re-triggering samples cut from the original |
| c02 | control | no | `GM/Samgir.wav` window: the rejected failure control |
| c03 | control | yes | `GM/Hybrid.wav`: GM voices over old Mix7 drums and low |
| c04 | variant | yes | Mix7 with only Air replaced by GM Air (zip idea C), GM stem scaled to the V7 Air RMS |
| c05 | variant | yes | Mix7 with only Dry replaced by GM Dry (idea D), same scaling |
| c06 | variant | yes | Mix7 minus Air |
| c07 | variant | yes | Mix7 minus Dry |
| c08 | variant | no | GM stems Air + Dry + Flute + Bass, no drums |
| c09 | emu | no | emu: `pad` Air (notes x1.2), `lead` Dry (x0.5): dark, long Air, short Dry |
| c10 | emu | no | emu: `lead` Air (x0.6), `battle-lead` Dry (x0.3): bright, short |
| c11 | emu | no | emu: `organ-darker` Air (x1.5), `bass` Dry (x1.0): dark, long |
| c12 | emu | no | emu: `organ-reedier` Air (x0.9), `town-lead` Dry (x0.4): reedy |
| c13 | emu | no | emu: `deep-organ` Air (x2.0), `pad` Dry (x0.3), no drums: very long Air |

The emu clips (c09-c13) render the Air and Dry tracks of `V7/Mix7.mid` (Hands and Low are sample triggers, so they are not used) through existing voices in `experiments/stone-age-fm/voices`, with note lengths scaled as above (the multiplier is on MIDI note length). Drums are a plain synthesised sine kick on the Low times and a noise tick on the Hands times. Voices are not fitted to the original; they only supply different timbres and decays. Rendered at 44.1 kHz and decimated to 22050.

The mix inside each emu clip is a fixed 0.6 Air, 0.4 Dry, 0.5 drums (peak-normalised parts). MIDI timing comes from the V7 tracks, which are Samgir's estimate (Dry is on an eighth grid, possibly wrong). Notes here are not a verified transcription.

## Not included

- M23 `g` and `latest-joint` (`scratch/m23-1-out/blind-1`): they cover t0 0 to 9.7 s (cut at 44.1 kHz), and the underlying `marinas-G.wav` and `mixchain-latest-joint.wav` are 18.5 s files from t0's start. The window starts at 29.38 s, so they cannot be compared there. They need a re-render over this window to join.

## Findings while building

- `V7/Mix7.wav` cross-correlates with the decoded t0 at lag 0 over this window (normalised peak 0.59).
- Stems in `V7/` sum to `Mix7.wav` (same gain), so swapping a stem is a plain subtraction and add.
- Equal-RMS matching is the loudness model here, not LUFS. Peak after matching is 0.97 at most.

## Round 1: single-variable variants around c11

Round 0 result: c06 and c01 on top; c11 was the only FM render that worked (organ-darker Air, bass Dry, synthesised drums). Round 1 changes one thing per clip against c11, same MIDI, same window, same equal-RMS match, no source audio except the anchor.

Regenerate from `experiments/stone-age-fm-mk2`: `uv run python -m candidates.build_round1` (output `scratch/rounds/round1/candidates/`, same layout and manifest as round 0, the hidden note names the variable and value).

| id | variable | change vs c11 |
|---|---|---|
| r1-01 | anchor | c06 (Mix7 without Air), reference_only |
| r1-02 | baseline | c11 reproduced (correlation 1.000) |
| r1-03 / r1-04 | brightness up / down | output level of harmonics 2, 3, 4 by +15 / -20 |
| r1-05 / r1-06 | decay shorter / longer | Air note length x0.75 / x3.0 (c11 x1.5) |
| r1-07 / r1-08 | detune wide / none | operator detune alternating 14/0 / all 7 (c11 6 to 8) |
| r1-09 / r1-10 | layers fewer / more | 3 of 6 operators / a second Air part an octave up at half level |

organ-darker is six additive carriers (algorithm 32, harmonics x0.5, 1, 1, 2, 3, 4), so "brightness" is the upper harmonics' levels, not modulation index. Brightness down and fewer operators are quiet changes (waveform correlation with c11 about 0.997), so they may be hard to hear.

## Parameter search and round 2

Rule from the round 1 feedback: every candidate is the anchor mix **c06** (Mix7 without Air: groove, drums, bass) plus one FM layer for the Air/lead role, never a bare FM render. The anchor is built from samples cut from the original, so all of round 2 carries that source audio; the anchor is the `reference_only` control and the layer is the thing under test.

`candidates/search.py` explores the layer's FM voice parameters in emu, offline, with no new dependencies. CMA-ES (`cma`) is not in the uv env, so it is seeded random sampling followed by a (mu+lambda) evolution strategy (mutate the 8 best, step shrinking from 25% to 7% of each range over the budget). The layer plays the V7 Air MIDI notes through a variation of `organ-darker`; its RMS is `layer_gain` (0.3 to 0.9) times the anchor's, so the anchor groove stays dominant.

Run in the background (logs and cache under `scratch/search/`, gitignored):

```sh
nohup uv run python -m candidates.search --minutes 12 --workers 8 > scratch/search/run.log 2>&1 &
```

Every evaluation is appended to `scratch/search/evals.jsonl` keyed by the SHA-1 of the canonical parameter JSON, so a rerun resumes and never re-renders a point. One render plus score takes about 0.1 s. (`scratch/search/old-bare/` holds the abandoned first search over bare FM renders.)

**Parameters** (ranges in `SPACE`): output level and harmonic ratio of each of the six additive operators (brightness, layers, ratios), detune spread, feedback on operator 6 (the only modulation index while the voice is algorithm 32, six carriers), envelope sustain, decay and release rates, note-length scale (decay), an optional octave-up layer, and `layer_gain`. Not searched: real FM algorithms with modulators, the anchor's drums and bass (they are fixed samples).

**Objective** (a distance of the *mixed result* from the original window, lower is closer; loudness equalised to the original's RMS first):

`score = band_LSD/10 + (1 - onset_corr) + (1 - chroma_cos)`

- band LSD: mean absolute difference of log band power in dB, STFT sizes 512, 1024, 2048, 4096 (75% overlap), 48 log-spaced bands 60 Hz to 9 kHz, both spectra floored 80 dB below the original's peak, **only over the bands where the V7 Air stem is within 30 dB of its peak** (bands 20 to 37, the layer's band).
- onset_corr: Pearson correlation of the positive spectral flux (1024 window, summed over all bands) with the original's.
- chroma_cos: mean frame cosine similarity of 12-bin chroma (55 to 2000 Hz).

Reference points on this window: anchor c06 1.04, Mix7 0.85 (plays the source Air), c11 layer on the anchor 0.95, white noise 2.26. The search finds about 0.62, better than Mix7, which says the objective is easy to satisfy and is **not** "% restored" and does not predict the listening rating. The listening rounds stay the judge.

**Round 2**: `uv run python -m candidates.build_round2` writes `scratch/rounds/round2/candidates/` (same layout, plus `params.json` and a copy of the transcribed MIDI): r2-01 the anchor alone, r2-02 the c11 layer, r2-03 and r2-04 the best distinct search results, r2-05 and r2-06 diverse ones (farthest in waveform correlation among results within 0.4 of the best score), r2-07 and r2-08 the same kind of layer driven by **transcribed notes** (Demucs `other` stem through basic-pitch, from worker C's `scratch/stems/<sha>/midi/other.mid`, 440 ticks per second, 51 notes against 25 in the V7 MIDI) with the c11 voice and the first searched voice that stays distinct. Selection rules: no pair of clips, anchor included, correlates above 0.98 (equal-RMS clips; `max_pairwise_corr` is in the manifest), and picks differ by more than 0.15 mean normalised parameter distance. Each hidden note has the score and the parameters changed against c11. Pass `--stems DIR` if the stems live elsewhere.

Search run recorded: 50229 evaluations in 12 minutes, best score 0.60 (LSD 4.3 dB, onset 0.90, chroma 0.92).
