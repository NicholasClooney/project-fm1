# Transcription cross-check (demucs + basic-pitch vs V7 MIDI)

Summary: demucs + basic-pitch ran over all 11 source oggs (about 12 min on CPU). On the t0 window the transcribed "other" stem finds almost every V7 Air/Dry onset (recall 0.75 to 1.0) but also adds about 50% extra notes (precision 0.43 to 0.65), and only about half the pitch classes agree for Dry. The bass stem does not match V7 at all (V7 has no bass line; Low is kick triggers). Across oggs only the repeat inside t0 is clear (cosine 0.82); other oggs reach 0.4 to 0.64 untransposed, which is not strong evidence of shared material.

## Run

From `experiments/stone-age-fm-mk2/`:

```
nohup python3 tools/transcribe_all.py > scratch/transcribe.log 2>&1 &   # resumable, cached by sha256
uv run python tools/crosscheck.py                                      # needs scratch/stems/index.json
uv run python -m unittest discover -s tools -p "test_*.py"
```

Inputs: `scratch/samgir-agent/upload/*.ogg` (11 files), `scratch/samgir-agent/V7/Mix7.mid`. `transcribe_all.py` decodes each ogg to 44.1 kHz stereo wav in `scratch/wav/`, calls `run_stems.process`, and writes `scratch/stems/index.json` (name to cache folder). Outputs: `scratch/crosscheck.{md,json}` (full table), `scratch/notes/`.

## Method

- V7 clock: Mix7.mid time 0 = t0 at 29.38177 s. Transcribed times are shifted onto that clock. Window = 4.897 s; "8 bars" = whole Mix7.mid (19.6 s).
- Transcribed Air-like = "other" stem notes with midi >= 66, Dry-like = below 66 (V7 Air is 67 to 84, Dry 53 to 67).
- Match: greedy one-to-one, onset within the tolerance (50/80/150 ms); onset-only, same pitch class, same exact pitch. P/R = precision/recall.
- Drums: basic-pitch is not used; onsets come from spectral flux on `drums.wav`, so only the onset column means anything for drums.
- Cross-ogg: 12 x frame (0.25 s) chroma of the t0 window template slid over each ogg's stem notes; cosine; also best over 12 transpositions. The t0 placement itself is excluded. No tempo scaling.

## Results (80 ms, window 4.9 s; rerun on the batch-run stems of 2026-12-19, which differ slightly from the first run (est 54 / 14 Air then, 50 / 12 now: another demucs pass);  8-bar figures in `scratch/crosscheck.md`)

| pair | est | ref | onset P/R | pitch-class P/R | exact P/R |
|---|---|---|---|---|---|
| other>=66 vs V7 Air | 12 | 8 | 0.50/0.75 | 0.50/0.75 | 0.50/0.75 |
| other<66 vs V7 Dry | 38 | 28 | 0.66/0.89 | 0.42/0.57 | 0.39/0.54 |
| other(all) vs V7 Air+Dry | 50 | 36 | 0.64/0.89 | 0.50/0.69 | 0.42/0.58 |
| bass vs V7 Dry | 14 | 28 | 0.79/0.39 | 0.07/0.04 | 0/0 |
| drums onsets vs V7 Hands+Low | 32 | 45 | 0.88/0.62 | n/a | n/a |
| drums onsets vs V7 Low | 32 | 17 | 0.50/0.94 | n/a | n/a |

Readings:

- Air pitches agree whenever the onset matches (pitch-class = exact = onset score), so V7 Air pitches look right. Dry loses about a third of matches on pitch class and more on exact pitch: octave and neighbour errors on either side, V7 Dry on an eighth grid may also be off.
- Transcribed onsets sit about 50 to 85 ms late of V7 for Air/Dry (best global shift -0.05 to -0.085 s; drums +0.04 s). The note files are not shifted.
- Bass: high onset precision against Dry but zero exact pitches. The bass stem is not the Dry line; V7 has no bass melody to compare with.
- Drums: V7 Low onsets are all found (recall 0.94 to 1.0); extra detections are hi-hat or snare energy. V7 Hands has ~28% not detected.
- Cross-ogg: `other` in t0 repeats at +9.8 s (cosine 0.82). The best placement in other oggs is 0.21 to 0.64 untransposed (medians 0.08 to 0.40), up to 0.71 with transposition (best of 12, so inflated). Treat cross-ogg sharing as unproven; the chroma of the bass stem is too sparse (5 to 450 notes per file) to say more. A real test needs beat-aligned, tempo-normalised templates.

## Note files for synthesis

`scratch/notes/<layer>_{transcribed,v7}.json`: plain list of `{start_s, dur_s, midi, vel}`, sorted, seconds from the window start, notes starting inside the 4.897 s window. `*_full.json` covers the 8 bars. Layers: `air`, `dry`, `bass` (transcribed only), and `hands`, `low` (V7 triggers only). Transcribed notes are raw basic-pitch output (no quantising, no clean-up, velocities 1 to 127 from model confidence).
