---
subject: "feat(stone-age-decode): import the Stone Age decode handover as a new experiment"
title: "Stone Age decode experiment"
---

- New experiment `experiments/stone-age-decode/`: the handover guide, research log, scripts and
  fitted settings from the one-day session that decoded Stone Age Online tracks into notes, parts
  and instruments (t1 v3.5 confirmed by ear, t0 v2 unfinished).
- `tools/restore_check.sh` rebuilds a working folder and re-runs the guide's two checks; on macOS
  the t1 v3.5 and t0 v2 scores match the guide (`docs/research/mac-restore-check.md`).
- Audio, MIDI files, note lists and the drum cuts from the game recording are not in the
  repository, so the scripts run only with those local files and the original tracks.
- Eight of the ten shortlist tracks are not started, and drums are still slices of the original
  recording, not rebuilt notes.
