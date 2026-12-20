---
subject: "feat(fm1-ram-portal): give the flash-loaded flasher its Wi-Fi config and a device-made session key"
title: "Flasher: Wi-Fi config record in the slot and an on-device session key"
---

- The flasher can read its Wi-Fi name and password from a record in the slot's last sector, so an app loaded from flash by the bootloader no longer needs per-device patching. `wifi_config.py` makes the record, or the whole slot image, from a wifi.txt path.
- With no key patched in, the app makes the session key from the chip RNG and shows it in the QR code. The launcher's patched values still work for run-ram.
- Host-tested only (record format, defects, key source, slot stays write-protected). Not run on a device.
