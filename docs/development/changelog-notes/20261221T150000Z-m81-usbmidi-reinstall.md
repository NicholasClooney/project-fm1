---
subject: "feat(fm1-ram-portal): add a USB MIDI reinstall module for the Wi-Fi flasher"
title: "Phone can reinstall the Wi-Fi flasher over USB MIDI"
---

- `wifi/m81-usbmidi/` holds a reusable JS module that picks the flasher slot for the installed firmware from `placements.json` and runs the flasher in RAM through MB v3.1's MIDI RUN (0x25). It patches a slot request into the app, so the flasher can write itself back.
- Host-tested against a simulated MB only. The flasher does not read the request yet (part B), and nothing has run on a device.
