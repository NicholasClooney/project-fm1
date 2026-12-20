# tools

Host scripts that build and package the Wi-Fi flasher v1 images ([design](../docs/development/wifi-flasher-v1.md)). Run from the experiment root. Outputs go to `scratch/m79/` (gitignored); each script prints size and SHA-256. Nothing here flashes; flashing happens only in the [device test](../docs/development/wifi-flasher-device-test.md), through M-Flasher.

- `slot_image.py [APP] [--out] [--no-pad]`: checks the flasher app (APP1 trailer, board 1, format 1, CRC16, at most 0x4FD80 B and 128 KiB) and writes the slot image for `[0xB9000, 0xD9000)`: the app verbatim, padded with 0xFF to 128 KiB. Default APP is `scratch/m79-flasher/flasher-write.app` (build it with `python3 -B wifi/m79-flasher/build.py --write`). Tests: `cd tools && python3 -m unittest test_slot_image`.
- `mb_image.sh [APP]`: pins the flasher write app into the modded MB (`wifi/m79-mb-wifi-menu/build.sh pin`) and copies the FM-1 `uboot.boot` to `scratch/m79/mb/`. A flasher change needs a new MB build. Needs the pi32v2 toolchain.

Status: both wired to parts 1 and 2. Neither could be run here (no toolchain).
