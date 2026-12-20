---
subject: "fix(stone-age-fm-mk2): save the factory bank ranking and require the pinned hash"
title: "Dry fit review fixes"
---

- `axes.dryfit --rank-bank` writes `scratch/axes/rank_bank.json` so the stage 1 table is reproducible.
- `factory_bank.decode` fails when the file pins no sha256 unless `--allow-unpinned` is given.
- Docs: drop agent names, link timbre-targets.md, and clarify that held-out windows check the stem-driven candidates.
