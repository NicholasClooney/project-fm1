---
subject: "feat(stone-age-decode): add a scorer calibrated on the ear's ranked pairs"
title: "Stone Age decode: a score tested against the ear"
---

- `experiments/stone-age-decode/tools/ear_score.py score` rates a rebuild against the original and prints
  its direction with every run: higher is closer. Bars that play the recording are left out of the total.
- `ear_score.py pairs` tests 22 measures on the six pairs of versions the user's ear has ranked. The old
  tone score and 17 others rank a pair wrongly or cannot tell it apart; the combined score uses the four
  that pass. Results are in `docs/research/score-calibration.md`.
- Still a filter, not proof: five ordered pairs are too few to validate a score, one of the versions is a
  reconstruction, and no measure here checks a single part.
