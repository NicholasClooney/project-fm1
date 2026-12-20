# Ideas

| Idea | Status | Outcome |
|---|---|---|
| RAM-only recovery/Wi-Fi portal for the FM-1, with the device URL shown as a QR code for a phone on the same LAN | tried | M34 import: host tests and QR matrix checks pass; not verified on a physical screen, camera or device |
| Keep a 64 KiB recovery region in the 1 MiB flash at [0xB9000, 0xC9000) | open | [layout-review.md](../research/layout-review.md): test in RAM first, no writes until partition tables are checked |
| Device hotspot, scanning, BLE receive, persisting the network, flashing | open | not implemented in the current lab |
