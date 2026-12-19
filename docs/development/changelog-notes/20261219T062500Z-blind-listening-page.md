---
subject: "feat(research): add a blind-listening page for M23-1 percussion candidates"
title: "Blind-listening page for percussion candidates"
---

- `tools/m23-1/blind/` serves a local page that plays the original reference and shuffled, loudness-matched candidates A/B/C/D with gapless switching, a short-segment loop, ratings, ranking and notes saved to JSON next to the manifest. See `docs/development/blind-listening.md`.
- Ships with a placeholder-audio generator from the G baseline. The browser UI itself is untested beyond a syntax check.
