---
subject: "fix(stone-age-fm-mk2): back up stale review data and reject non-object bodies"
title: "Review page keeps stale data and rejects bad posts"
---

- A mapping that no longer matches the manifest now renames `mapping.json` and `results.json` with a timestamp instead of overwriting the results.
- A POST whose body is not a JSON object returns 400.
