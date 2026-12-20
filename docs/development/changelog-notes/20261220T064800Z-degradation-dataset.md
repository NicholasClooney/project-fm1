---
subject: "feat(stone-age-fm-mk2): render controlled damage clips and train per-axis distance heads"
title: "Degradation dataset and per-axis distance heads"
---

- New `degrade/` package in stone-age-fm-mk2 renders the t0 window and the synthetic anchor with known damage (wrong notes, muddy, harsh, thin, dry, level, timing, stereo width, pan) at six severities: 13,802 stereo 44.1 kHz clips, features cached under scratch.
- Per-axis ridge heads rank each damage type; held-out axis accuracy 0.995 on unseen seeds, but they transfer poorly between sources.
- The synthetic anchor is still mono, so it has no width clips; see docs/technical/degradation-dataset.md.
