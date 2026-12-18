---
subject: "feat(emu): add offline DX7 renderer on the msfa core"
title: "Offline DX7 renderer"
---

- `emu.py` renders FM1 155-byte voices to stereo float audio, several parts at once, with `emu.write_wav` and `emu.play`. The Apache-2.0 msfa core is vendored in `third_party/msfa/` and compiled on first use.
- `test_emu.py` checks pitch, output level steps, envelope shape and the E.PIANO 1 and organ voices. No hardware recording was compared; FM1 filter, reverb and delay are not modelled. See `docs/research/mac-emulator-engines.md`.
