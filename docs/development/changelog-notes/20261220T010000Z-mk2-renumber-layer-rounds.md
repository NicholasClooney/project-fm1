---
subject: "fix(stone-age-fm-mk2): renumber layer rounds to 5 to 7"
title: "Layer rounds no longer overwrite rounds 3 and 4"
---

- `candidates.build_rounds` now builds rounds 5, 6 and 7 (default `--rounds 5 6 7`, output `scratch/rounds/round5` to `round7`), because rounds 3 and 4 belong to `build_round3.py` and `build_round4.py`.
