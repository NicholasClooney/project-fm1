# tools

Host scripts that build and package the Wi-Fi flasher v1 images ([design](../docs/development/wifi-flasher-v1.md)). Run from the experiment root. Outputs go to `scratch/m79/` (gitignored); each script prints size and SHA-256. Nothing here flashes; flashing happens only in the [device test](../docs/development/wifi-flasher-device-test.md), through M-Flasher.

- `slot_image.py [APP] --wifi WIFI_TXT [--out]`: checks the flasher app (APP1 trailer, board 1, format 1, CRC16, at most 0x4FD80 B and 128 KiB), then has `wifi/m79-flasher/wifi_config.py` build the 128 KiB slot image for `[0xB9000, 0xD9000)`: app, 0xFF padding, Wi-Fi config sector at `0xD8000`. **The image holds the Wi-Fi password in clear**: it stays in gitignored `scratch/`, mode 600, never committed. `--check` validates the app only. Default APP is `scratch/m79-flasher/flasher-write.app`. Tests: `cd tools && python3 -m unittest test_slot_image`.
- `mb_image.sh [APP]`: pins the flasher write app into the modded MB (`wifi/m79-mb-wifi-menu/build.sh pin`) and copies the FM-1 `uboot.boot` to `scratch/m79/mb/`. The MB pin covers the app length and SHA-256 only, not the config sector. A flasher change needs a new MB build. Needs the pi32v2 toolchain.

Status: both wired to parts 1 and 2. Neither could be run here (no toolchain).
