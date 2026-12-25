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
- **Open** — if the music decode work becomes its own public repo, page-to-agent feedback must work without tmux-agents. v1: keep Copy all and paste into any agent chat. Later: the page's own small local server appends verdicts to a file in the repo that any agent reads (agent-agnostic), with tmux-agents only as an optional notifier. Raised by the user 2026-12-25.
- **Approved, part of the listening-queue page** — the agent marks every new-sound entrance first (spectral novelty), each with a short clip; the user only confirms with buttons: new instrument / same as an earlier one / not new, plus an optional name. Human time goes to naming, grouping and counting, where measures are weakest (t0: agent split ~10 instruments, the user's 8 markers were right). Raised by the user 2026-12-25.
