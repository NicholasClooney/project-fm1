---
subject: "feat(stone-age-fm-mk2): add A/B and high band only to the review page"
title: "Review page: A/B and high band only"
---

- An A/B button switches between the original and the candidate you were last on, at the same playhead, with no restart (key `B`).
- A "High band only" toggle (key `H`) plays everything, original and candidates alike, through the same 1 kHz high-pass (two biquads, 24 dB per octave).
- Both are big touch targets; old rounds work unchanged. Checked with `node --check` and the review tests only, not on a real phone.
