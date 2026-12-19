---
subject: "feat(tidepool): import upstream Tidepool firmware as a squashed subtree"
title: "Tidepool firmware imported into firmware/tidepool"
---

- `firmware/tidepool` holds the upstream Tidepool ambient loop firmware for the FM1, exactly as upstream revision 3c2e588. Its `base` folder is the fm1-base submodule, so clone with `--recursive`.
- Nothing is built or flashed from it yet; later commits add Bluetooth audio, autosave and a browser emulator.
