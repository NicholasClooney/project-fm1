# Technical docs

- [review-page.md](review-page.md): blind review page, manifest contract, results format.
- [candidates.md](candidates.md): the 13 calibration candidates for the t0 window, how each is made, how to regenerate.
- [next-steps.md](next-steps.md): work after round 0 (model downloads to vet, CMA-ES fitting, the ear model).
- [toolchain.md](toolchain.md): demucs and basic-pitch venvs, pins, weights and `tools/run_stems.py`; the CLAP and MERT embedding venv, revisions and sha256.
- [transcription-crosscheck.md](transcription-crosscheck.md): demucs + basic-pitch over the 11 oggs vs the V7 MIDI, `tools/transcribe_all.py`, `tools/crosscheck.py`, note files.
- [note-cleanup.md](note-cleanup.md): scripted note clean-up (onset snap, harmonic dedupe, threshold), cleaned vs raw vs V7 on t0, round 3.
- [layer-rounds.md](layer-rounds.md): rounds 5 to 7, anchor plus one FM layer, search against the Demucs other stem, phone review.
- [level-and-space.md](level-and-space.md): high-band level fit, reverb/delay search, what the FM1 can reproduce, round 4.
- [reverb-sweep.md](reverb-sweep.md): reverb sweep around r4-08 (289 cells), scoring, the reverb review round, which settings the FM1 CCs can reproduce.
- [reverb-voice-search.md](reverb-voice-search.md): voice search scored after the r4-08 reverb, plateau stopper, round 9 builder (no point beat r4-08).
- [timbre-targets.md](timbre-targets.md): averaged single-note timbre targets from repeated onsets across the 26 tracks, format, method, provenance and limits.
- [degradation-dataset.md](degradation-dataset.md): controlled damage of the t0 window (nine axes, stereo 44.1 kHz, 13.8k clips) and per-axis distance heads, `degrade/`.
- [per-axis-scores.md](per-axis-scores.md): notes, timbre, space (stereo) and level scored separately, Pareto layer search, one-axis candidates (M30).
- [window-compare.md](window-compare.md): t0 window A/B/C/D file (Mix7 with only Air or only Dry replaced by FM), per-layer files, B vs old GM numbers, per-note MIDI check (M40).
- [pairwise-review.md](pairwise-review.md): phone pairwise page (A / B / same vs the original), Bradley-Terry pair selection, pool builder (M30 D).
