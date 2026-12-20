---
subject: "fix(fm1-ram-portal): use one launcher that sets the session key and refuse a zero key"
title: "One launcher, with a random session key"
---

- The root `launch.py` left the placeholder session key `00000000` in the image, so the QR carried it and every upload got 403. It is removed. `rust-poc/phase2/launch.py` is the only launcher: it writes a random key, refuses an all-zero one and finds the macOS M-Flasher app.
- The Phase 3.5 image shows “No session key” instead of a QR if its key is still zero. Run `python3 rust-poc/phase2/launch.py wifi.txt`, with `recovery.app` beside it.
- Checked offline only. No device was involved.
