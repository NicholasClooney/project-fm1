---
subject: "feat(stone-age-fm-mk2): calibrate scorer weights to the pairwise answers"
title: "Scorer calibrated to pairwise listening"
---

- `tools/calibrate_scorer.py` fits axis and MERT L8 weights to the pairwise answers (Bradley-Terry, ridge) and reports leave-one-out agreement against the current scorer.
- `tools/calibrated_search.py` rescoring, mutation and MERT rerank of cached evaluations; `embed/pairwise_vectors.py` embeds the pool clips.
- With 24 decisive answers the fit is noisy; treat the weights as a hint, not a result.
