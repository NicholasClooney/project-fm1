---
subject: "feat(stone-age-fm-mk2): add a phone pairwise review with Bradley-Terry pair selection"
title: "Phone pairwise review"
---

- New `python -m review.pairwise` page: two 3 s stereo clips against the original, tap A, B or Same; a Bradley-Terry fit picks the next most informative pair and shows a live ranking, results saved to `scratch/pairwise/results.json`.
- `tools/build_pairwise_pool.py` builds the pool from the one-axis candidates, top candidates of earlier rounds and degraded anchors. See docs/technical/pairwise-review.md.
- Not done: the user's ratings; clips are not loudness matched on purpose.
