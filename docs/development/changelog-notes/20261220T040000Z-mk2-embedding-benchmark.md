---
subject: "feat(stone-age-fm-mk2): benchmark CLAP, MERT and spectral distances against the ratings"
title: "Embedding benchmark for the stone-age-fm-mk2 ratings"
---

- New `embed/` package in `experiments/stone-age-fm-mk2`: loads every rated candidate of rounds 0 to 5, embeds them with CLAP and MERT, and reports the Spearman of each distance-to-original metric against the ratings (`python -m embed.benchmark`).
- Pinned, hashed lock for an isolated embed venv (`tools/requirements/embed.txt`) and scripts that fetch the weights at pinned revisions, check sha256 and convert them to safetensors.
- Findings in `docs/research/embedding-benchmark.md`: MERT layer 8 is the best lead; the STFT baseline is weak and flips sign in rounds 3 and 4. Research only; MERT's licence forbids shipping it.
