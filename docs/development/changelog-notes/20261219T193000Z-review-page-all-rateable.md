---
subject: "fix(stone-age-fm-mk2): make every candidate rateable and read the manifest from candidates/"
title: "Review page rates every candidate"
---

- Every candidate is now blind-rateable on the review page; `reference_only` is only recorded in `results.json`.
- The data dir may keep `manifest.json` and the WAVs inside `candidates/`. The page also answers `/favicon.ico` with 204.
