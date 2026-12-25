# Review ideas

Listening requests and outcomes for Stone Age Online rebuilds.

- **Implemented** — compare the original with synchronized instrument lanes, On/Solo controls, a piano roll, loops and timed comments. The supplied catalog covers t1 v3.4.
- **Available locally** — switch to t1 v3.5 or t0 v2 in the same page. Both were built from handover notes and rendered stems. The audio and generated catalogs stay private. Detailed listening review of t0 is pending.
- **Implemented** — serve IBM Plex from the checkout for offline listening. Git LFS stores all six font files.
- **Resolved** — the click test uses the existing playhead position at 40% of the visible timeline. Clicking a note must select it and seek to its start.
- **Improved** — smooth the jumpy playhead during long listening sessions. Smaller waveform batches reduced frame cost. The reported progressive slowdown remains unconfirmed.
- **Implemented** — Space toggles playback once across controls and leaves typing alone. Add note opens at the playhead with Enter to save and Escape or an outside click to discard.
- **Implemented** — listen to the ten shortlisted originals before rebuilds exist. Tap New part here or press M to mark an entrance without naming it. Edit, delete and exchange per-track notes as JSON, with seconds and bar numbers where known.
- **Implemented** — tap a timeline flag to edit or delete it in place. Drag with a mouse or finger to preview the time and available bar, then release to save without seeking or snapping.
- **Implemented** — keep notes beside the timeline on wide screens and below it on phones. Tap an entry to seek and edit. Copy all includes the current version’s completed and open notes in time order, with a manual fallback on LAN browsers.
- **Implemented** (M99, 2026-12-25) — page-to-agent feedback without tmux-agents. The queue page's own server appends each verdict to `scratch/verdicts.jsonl`, which any agent reads; `tools/verdicts_settle.py` copies settled ones into the ear-verdict ledger. A tmux-ask note to the item's owner is optional. Copy all stays as the fallback. Raised by the user 2026-12-25.
- **Implemented, waiting for the user's first session** (M99, 2026-12-25) — the listening queue: one list of everything waiting for the ear, each item with its mission, one question, a default, files to play and A / B / same buttons plus a note. Workers add items with `tools/queue_add.py`. Rounds that fail automatic checks are shown with the result. M95's two-bar drum review is on it as 44 items.
- **Implemented, waiting for the user's answers** (M99, 2026-12-25) — the agent marks every new-sound entrance first (spectral novelty per band), each with a short clip; the user only confirms with buttons: new instrument / same as an earlier one / not new, plus an optional name. Human time goes to naming, grouping and counting, where measures are weakest (t0: agent split ~10 instruments, the user's 8 markers were right). On t0 it gives 11 marks for the user's 8 markers: see [entrance marks on t0](../research/entrance-marks-t0.md). Raised by the user 2026-12-25.
- **Open** (agent's suggestion, M99) — let one entrance mark hold two instruments, and let the user drag a mark that sits early. On t0 the mallet and the plucked string share one mark that is 1 s early.
- **Open** (agent's suggestion, M99) — apply an item's default by itself once it has waited long enough, and write that into the ledger as "no answer, default applied".
