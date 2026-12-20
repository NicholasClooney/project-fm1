# tools

Host scripts that build and package the Wi-Fi flasher v1 images ([design](../docs/development/wifi-flasher-v1.md)). Run from the experiment root. Outputs go to `scratch/m79/` (gitignored); each script prints size and SHA-256. Nothing here flashes; flashing happens only in the [device test](../docs/development/wifi-flasher-device-test.md), through M-Flasher.

- `slot_image.py [APP] [--out] [--no-pad]`: checks the flasher app (APP1 trailer, board 1, format 1, CRC16, at most 0x4FD80 B and 128 KiB) and writes the slot image for `[0xB9000, 0xD9000)`: the app verbatim, padded with 0xFF to 128 KiB. Default APP is `scratch/m79-flasher/flasher-write.app` (build it with `python3 -B wifi/m79-flasher/build.py --write`). Tests: `cd tools && python3 -m unittest test_slot_image`.
- `mb_image.sh [MB_SRC]`: runs `make all` in the m-bootloader tree and copies the FM-1 products (`stage-ram.bin`, `uboot.boot`, `uboot.fwsc`) to `scratch/m79/mb/`. Needs the pi32v2 toolchain.

Status: `slot_image.py` is wired to the part 1 flasher build. `mb_image.sh` still defaults to the unmodified `wifi/m-apps/m-bootloader`; TODO(part 2): point it at the modded MB when it lands.
