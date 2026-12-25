---
subject: "fix(stone-age-decode): add the hits t1's sample drum layer lacked"
title: "Missing hits in t1's sample drums"
---

- The user heard fewer hits in our drums than in the original. Most of it was the review clip, which
  played one voice against a band that holds several drums; the clips now play the whole kit through
  the same filter as the original.
- `tools/t1_sample_onsets.py` counts hits per band and bar against the original. The note list gained
  second strokes 92 ms after the beat and other missing hits (1372 to 1713 notes). Missing hits went
  from 147 to 96; the thump under 88 Hz and hat strokes above 1.5 kHz are still short.
