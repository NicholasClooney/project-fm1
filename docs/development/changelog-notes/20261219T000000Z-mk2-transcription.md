---
subject: "feat(stone-age-fm-mk2): add cached transcription pipeline and V7 cross-check"
title: "Transcribe all 11 StoneAge sources and check them against V7"
---

- `tools/transcribe_all.py` runs Demucs and basic-pitch over every source ogg (cached, resumable); `tools/crosscheck.py` scores the t0 window against the V7 MIDI and writes per-layer note files.
- Results: Air and Dry onsets are mostly found but with many extra notes; the bass stem does not match V7. Cross-ogg repeats are unproven. See docs/technical/transcription-crosscheck.md.
