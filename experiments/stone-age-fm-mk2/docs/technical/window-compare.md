# t0 window A/B/C/D comparison and MIDI check (M40)

Summary: three scripts in `tools/` build a 20 s file (A original, B Mix7, C Mix7 with only Air replaced by an FM render, D with only Dry replaced), per-layer solo / in-mix / muted files, a numbers-only B vs old GM report, and a per-note check of the V7 Air and Dry MIDI. Audio stays in gitignored `scratch/m40/`. Everything is numeric; nobody has listened.

```
cd experiments/stone-age-fm-mk2
python -m tools.m40_compare      # scratch/m40/out/*.wav, info.json (needs the scratch/samgir-agent bundle and scratch/axes/dryfit2.jsonl)
python -m tools.m40_midi_check   # scratch/m40/midi_check.json
python -m tools.m40_gm_diff      # scratch/m40/gm_diff.json
python -m tools.m40_page         # scratch/m40/out/index.html (audio linked, not embedded)
```

- Window: t0 sample 647868, 4.897 s. Cross-correlation with Mix7 peaks at offset 0 within +-2 s of this start. The unfiltered global maximum is a false peak at the bar-length loop positions (drums only), so search near the old start or high-pass first.
- Mix7's four stems sum to Mix7 (error 6e-5), so replacing one layer is `mix - stem + new`. Replacement layers are scaled per channel to the old stem's RMS (level and pan kept).
- Air = c11 voice with the r4-08 hall; Dry = best row of `dryfit2.jsonl`, no reverb. The emu velocity curve differs from Mix7's `(v/127)^2` render, so per-note loudness is not controlled.
- MIDI check flags only; it never deletes or quantises. Hands and Low keys are pad slots (triggers), not pitches. A drum trigger within 30 ms is true for most onsets, so it is evidence, not a flag.
- Serve: `python -m http.server PORT --bind 127.0.0.1 --directory scratch/m40/out` then `ts-serve PORT`.
