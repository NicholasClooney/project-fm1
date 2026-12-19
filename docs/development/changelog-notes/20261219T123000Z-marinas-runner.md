---
subject: "feat(marinas): add resumable overnight runner and preset clustering"
title: "Marinas overnight runner"
---

- `python -m tools.marinas.runner` runs checkpointed per-track and per-class fit jobs; reruns resume (see docs/technical/marinas-lab.md).
- Clustering and shared-instrument ranking are in `tools/marinas/cluster.py`. The real fit job waits for the core and metrics modules.
