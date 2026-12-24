---
subject: "feat(stone-age-decode): extract the t0 whoops three ways and measure the leak"
title: "Stone Age t0: whoops extracted from the original, with leak numbers"
---

- `tools/t0_whoops_extract.py` cuts the vocal-like whoops of bars 21 to 28 from the original three ways
  (Demucs vocals stem, the stem with a band limit and a gate, the stem cleaned with v3's drums as a model)
  and writes listening files, including v3 with the cleanest whoops added.
- Each method gets one leak number: what is left of the drums and the mallet against the whoops' own
  level. The stem cleaned with v3's drums is cleanest at -22.4 dB (plain stem -14.1 dB).
- Pending the user's ear; t0 v3 itself is unchanged and no audio is committed.
