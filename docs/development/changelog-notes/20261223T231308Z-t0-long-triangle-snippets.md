---
subject: "fix(stone-age-decode): cut the long-triangle snippets from the start of bar 26"
title: "Stone Age t0 long-triangle snippets start in the right place"
---

- `tools/t0_marker_check.py` now cuts the two long-triangle snippets from 60.2 to 64.2 s, so they hold
  the whole tone of bar 26 instead of its last second.
- Whether that tone is the triangle or part of the mallet's long note is still open.
