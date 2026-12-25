---
subject: "feat(stone-age-decode): add a check list per part with missing and extra hits"
title: "Stone Age decode: a check list per part"
---

- `experiments/stone-age-decode/tools/check_part.py check` checks each part of a rebuild against the
  original and prints pass or fail with reasons: every missing or extra hit with its bar and step, hits
  that are too quiet, late hits, notes cut short, level and stereo per section, partials of the catalogued
  hit and the note count against the melody. Bars that play the recording are left out.
- It flags what the ear found and no earlier check did: the sample drums' low drum lacks hits of the
  original in bars 1 and 2 (the bottom octave, steps 10 and 12 missing, three more too quiet).
- On ten versions it agrees with the ear's verdicts (t1 v3.5 passes, synthesized and sample drums fail,
  t0 v3 fails more parts than v2). It misses the bass run of t1 v3.4 and the choked mallet of t0 v3.
  Limits and results are in `docs/research/part-check-results.md`. A pass is a filter, not proof.
