---
subject: "feat(track-review): add a listening queue with button verdicts"
title: "Answer everything waiting for your ear from one list"
---

- The track review site has a new page, `queue.html`: one list of what waits to be heard, each item with its
  mission, one question, a default, the files to play and A / B / same buttons with an optional note.
- Each answer is saved at once to a local file by the page's own server, with no pasting back. Copy all
  stays as a fallback and also carries answers the server could not save.
- Workers add an item with `tools/queue_add.py`; a round that failed its automatic check is still shown,
  with the result. `tools/queue_import_m95.py` puts M95's two-bar drum review on the list.
- `tools/verdicts_settle.py` copies settled answers into the ear-verdict ledger. A tmux-ask note to an
  item's owner is optional and off by default.
- An item's default is shown but not applied by itself yet.
