---
subject: "feat(tools): identify StoneAge instruments and FM voice recipe hints"
title: "StoneAge instrument analysis"
---

- New `tools/analyze_instruments.py`, `beats_beat_this.py` and `build_instrument_profile.py` tag instruments per Demucs stem and measure timbre; results in `profiles/stoneage-instruments.json` and `docs/research/stoneage-instruments.md`.
- Recipe hints are rule-based and unlistened; all 26 tracks are covered; Demucs stems leak, so treat tags as hints.
