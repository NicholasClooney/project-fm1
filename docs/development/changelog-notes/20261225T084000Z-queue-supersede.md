---
subject: "feat(track-review): supersede queue items when a round is rebuilt"
title: "Rebuilt rounds replace their old queue items"
---

- `tools/queue_import_m95.py <review> --round r2` adds the rebuilt two-bar review as new items and marks
  the earlier ones superseded. Nothing is deleted, and answers already given stay with the old items.
- The queue page hides superseded items and counts them apart. Tick "show superseded" to see them, greyed.
- Only the M95 import supersedes so far; `queue_add.py` has no flag for it.
