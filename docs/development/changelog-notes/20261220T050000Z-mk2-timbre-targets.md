---
subject: "feat(stone-age-fm-mk2): build averaged timbre targets from repeated onsets"
title: "Averaged timbre targets for stone-age-fm-mk2"
---

- New `targets/` package: finds repeated onsets of the same note across the 26 tracks, aligns them to the sample, averages them with equal weight per track and masks by coherence, writing stereo single-note wavs under `scratch/targets/`.
- `docs/technical/timbre-targets.md` records the format, the method and a provenance table per pitch. Only 8 of 34 pitches are graded good; the targets are a cross-track consensus and have not been listened to.
- `embed/target_check.py` tests whether MERT or spectral distances find held-out t0 notes with these targets (no better than chance).
