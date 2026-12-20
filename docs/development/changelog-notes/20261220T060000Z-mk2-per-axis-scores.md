---
subject: "feat(stone-age-fm-mk2): score the layer on separate axes and search a Pareto set"
title: "Per-axis scores and a Pareto layer search"
---

- New `axes/` package scores a layer against the Demucs 'other' stem on four separate axes (notes, timbre, space incl. stereo side energy and L/R correlation, level) and `python -m axes.search` optimises each axis separately plus a Pareto front, cached under `scratch/axes/`.
- Layers render in stereo (pan, hall reverb with adjustable width). `axes.pick` chooses a balanced base and variants that differ on one axis by a clear step, adds the basic-pitch transcription match and held-out window scores.
- Not done: fit from averaged single notes (worker-2), FM1 factory preset seeds, partial-track fit of the dry voice. See docs/technical/per-axis-scores.md.
