---
subject: "feat(stone-age-fm-mk2): add --round to the review page"
title: "Round-aware review page"
---

- `uv run python -m review --round N` reads `scratch/rounds/roundN` and keeps ratings and the hidden mapping per round; the page shows the round number.
- Without `--round` it still uses `scratch/review`.
