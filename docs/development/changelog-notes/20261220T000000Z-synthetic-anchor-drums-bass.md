---
subject: "feat(stone-age-fm-mk2): fit FM drums and bass to the stems and build a synthetic anchor"
title: "FM drums and bass fitted to the t0 stems"
---

- `candidates/synth_drums_bass.py` searches emu FM voices for three drum classes and the bass against the Demucs stems and rebuilds c06 with them; see `docs/research/synthetic-anchor.md`.
- The fit is slightly worse than the sample parts (drums loss 2.09 against 1.79). The Dry part is still sample audio.
