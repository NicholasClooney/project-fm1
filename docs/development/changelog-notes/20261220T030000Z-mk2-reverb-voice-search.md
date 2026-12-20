---
subject: "feat(stone-age-fm-mk2): search the voice under the r4-08 reverb"
title: "Voice search scored through the r4-08 reverb"
---

- `candidates/search_other_reverb.py` restarts the 'other' stem voice search from the top 20 points, scoring each point after the hall reverb, with a wall cap and a plateau stopper.
- `candidates/build_round9.py` ranks the best points with the ear model against r4-08 and builds a review round when any beats it.
- The run plateaued at loss 1.1824 and no point beat r4-08 on the ear model, so no round was built. See docs/technical/reverb-voice-search.md.
