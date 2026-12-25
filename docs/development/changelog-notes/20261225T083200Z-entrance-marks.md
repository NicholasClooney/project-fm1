---
subject: "feat(track-review): mark new-sound entrances for the user to confirm"
title: "Confirm the agent's entrance marks instead of marking by hand"
---

- `tools/entrances.py` marks every place in a recording where a new sound seems to enter and cuts two clips
  per mark: the moment in the mix, and only the bands that were new.
- The queue page's Entrances tab shows the marks on a timeline. Answer each with New instrument, Same as an
  earlier one (pick which) or Not new, and name it if you like.
- On t0 it gives 11 marks for the user's 8 markers: five of six entrance moments within 0.4 s, the mallet
  and plucked string share one mark that sits 1 s early, and four marks are extra.
- Tuned on t0 only. Two instruments entering together get one mark.
