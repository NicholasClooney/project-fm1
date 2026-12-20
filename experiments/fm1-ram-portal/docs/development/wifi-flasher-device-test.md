# Wi-Fi flasher device test (three steps)

Run in order on the user's one FM-1, one step at a time. **Ask the user before each step and again before any write command; proceed only on their on-the-spot yes.** Stop on any stop condition, then follow Rescue. Design: [wifi-flasher-v1.md](wifi-flasher-v1.md). Decision: [standalone flasher](../decisions/2026-12-21-wifi-flasher-standalone.md). Use only the launcher `wifi/phase2/launch.py`.

## Before step (a)

All from the experiment root. Build outputs are gitignored.

1. Build both flasher apps and the images (toolchain as in [phase35](../../wifi/phase35/README.md): `TOOLCHAIN`, `PI32V2_RUST`):
   `python3 -B wifi/m79-flasher/build.py` → `scratch/m79-flasher/flasher-dry.app` (reads flash, writes nothing; step a)
   `python3 -B wifi/m79-flasher/build.py --write` → `scratch/m79-flasher/flasher-write.app` (writes only `[0x4000, 0x93000)`; goes into the slot)
   `python3 -B wifi/m79-flasher/build.py --check` (offline overlay and type check, no toolchain)
   `python3 tools/slot_image.py --wifi PATH/wifi.txt` → `scratch/m79/slot.bin` (128 KiB: the write app, 0xFF padding, then the Wi-Fi config sector at `0xD8000`, built by `wifi/m79-flasher/wifi_config.py`; refuses an app that does not fit). **`slot.bin` contains the Wi-Fi password in clear.** It lives only in gitignored `scratch/`, mode 600, never committed or shared; delete it after the test (`rm -P` is not reliable on SSD, so use a throwaway test network and change that password afterwards).
   `tools/mb_image.sh` → pins `flasher-write.app` into the modded MB ([wifi/m79-mb-wifi-menu](../../wifi/m79-mb-wifi-menu/README.md): m-bootloader v3.1 + the WIFI item) and writes `scratch/m79/mb/uboot.boot`. Needs `TOOLCHAIN`, `PI32V2_RUST`, `UPKR`. **The MB trusts one exact app (length + SHA-256, not the config sector): rebuild the flasher and you must rebuild the MB; a new Wi-Fi password only changes the config sector.** Packed size must stay within 16,112 B (expected 15,130 B, 982 B spare). Run `sh wifi/m79-mb-wifi-menu/build.sh test` (Linux) or `test-mac` first.
2. Record each size and SHA-256 in the table at the end. Run `python3 -B wifi/m79-flasher/check.py` and the host tests of parts 2 and 3 first; stop if any fails. Check the firmware package for step (c) now: `python3 -B wifi/m79-flasher/inspect_pkg.py PACKAGE.fwsc` must show the known Sleep 3 SHA-256 and a sector plan inside `[0x4000, 0x93000)`.
3. Copy `wifi/portal/wifi.example.txt` to `wifi.txt` and fill in a separate WPA2 test SSID (never commit or share it). Phone and FM-1 on that network only.
4. `cp scratch/m79-flasher/flasher-dry.app wifi/phase2/recovery.app` (gitignored; check first that no `recovery.app` you need is overwritten), then `python3 wifi/phase2/launch.py wifi.txt`. Expect `APP1 and config valid. Dry run only.`

## Step (a): RAM run, dry run, no flash writes

1. FM-1 in DOWNLOAD MODE. Run `python3 wifi/phase2/launch.py wifi.txt --run`.
2. Expected: QR and IP on the FM-1 screen; phone opens the flasher page. The page banner and every reply say dry (`"dry":true`). Select a firmware package and run it: `/check`, then each sector answered `dry`. Expect the planned sector list for the chosen firmware and a final "dry run, nothing written" result.
3. Step (a) uses `launch.py`, which patches its own Wi-Fi config and key into the RAM app (not `slot.bin`). Stop if: no QR or "No session key", 403 after a fresh scan, a reply with `"dry":false`, any `erased` or `denied` count above zero, any flash write reported, screen hang over 60 s.
4. Exit with REC or power off. Normal reboot must show unchanged Tidepool and saves.

## Step (b): backup, then write the flasher slot and the modded MB

1. Full-chip backup through M-Flasher (download mode, exit the GUI afterwards) and through the Wi-Fi backup (`launch.py --run`, "read full flash"). Compare: the two 1,048,576 B files must be identical, with `FM1-Analyzer.html`. Keep the original `.bin` and `.json` with their SHA-256. **Stop if they differ or the backup is incomplete.**
2. Confirm with the user again. Two writes, each separately confirmed:
   - **MB:** `/Applications/M-Flasher.app/Contents/MacOS/M-Flasher bootloader --file scratch/m79/mb/uboot.boot` (the documented route for a `uboot.boot`, see the [m-bootloader README](../../wifi/m-apps/m-bootloader/README.md#install); it writes only the boot area, keeps the chip-key record). Not yet run with a locally built `uboot.boot`.
   - **Slot at `0xB9000`:** **route unknown.** M-Flasher has no command that writes an arbitrary range (its commands: find, download-mode, restart, info, backup, restore, firmware, bootloader, run-ram). The only candidate is `restore` of a full 1,048,576 B image made from the step (b) backup with `scratch/m79/slot.bin` patched in at `0xB9000` (and `--keep-bootloader` so it leaves the new MB alone). The slot image already includes the config sector, so one write covers `[0xB9000, 0xD9000)`. What `restore` writes, skips (config, key record) or verifies is not documented in this repo. Decide this with the user and read M-Flasher's source or docs before any slot write; do not improvise. Do the slot write before the MB, or the WIFI item shows `BAD SLOT` by design.
3. Expected: boot reaches the normal menu; **WIFI** is the last item (FM-1 only); Tidepool plays as before, saves intact. Select WIFI: the QR screen, flasher page loads from the slot copy.
   The slot app reads its Wi-Fi config from the config sector at `0xD8000` (part of `slot.bin`) and generates the session key on the device: it appears in the QR and URL, nothing is patched in. Stop if the screen shows "No session key" (dead RNG) or no network: do not retry, check `slot.bin` against the flash read back.
4. Refusal texts (the item stays in the menu, nothing written, no retry):

| Screen | Meaning | Action |
| --- | --- | --- |
| `WIFI NOT PINNED` | MB built without a pin | rebuild with `tools/mb_image.sh` |
| `BAD SLOT` | length outside 16 to 131,072 B or out of bounds | check the slot write |
| `READ ERROR` | flash read failed | stop, re-run the backup compare |
| `NOT AN APP` | no `APP1`, wrong board or format | check the slot content against `slot.bin` |
| `BAD CRC` | CRC16 mismatch or the trailer changed between reads | stop, compare slot bytes |
| `NOT TRUSTED` | SHA-256 differs from the pin | slot app and MB pin are from different builds |

   After the app exits, `WIFI APP EXITED` and the menu return. Any other behaviour, a hang over 60 s, a blank screen or a reboot loop is a stop condition: Rescue.
5. Stop if: any refusal text above, the MB does not reach the menu, the WIFI item is missing, the slot read back via the Wi-Fi backup differs from `slot.bin`, Tidepool or saves changed, any sector differs from the backup outside the two written ranges (boot area, slot).

## Step (c): flash one real firmware over Wi-Fi

1. Confirm with the user. Use one known-good firmware package already restorable from the backup.
2. From the flasher page (the write build, started from the new MB menu entry): upload the package, wait for `/check`, then the sectors run. Only `[0x4000, 0x93000)` can be written; the guard refuses the MB area and the slot. Expected: progress, per-sector verify, final "verified", reboot into the new firmware.
3. Check: boots, saves intact, flasher entry still works. Re-run the Wi-Fi backup and compare against the pre-write backup: only the firmware sectors differ.
4. Stop if: verify fails, power or Wi-Fi drops (do not retry blindly), a sector outside the target changes. Record the result, then add the version to the [support list](../decisions/2026-12-20-wifi-v1-support.md) only if the user confirms.

## Rescue

REC works first in the modded MB, before any menu item, and enters ROM download mode (independent of flash). Use M-Flasher `restore` with the step (b) backup `.bin` and `.json` (without `--keep-bootloader`, so the stock boot area comes back), then power-cycle. The USB_KEY dongle still forces download mode if the boot area is broken ([SPEC §4.3](../../wifi/m-apps/m-bootloader/docs/SPEC.md)). If REC is not available, stop and ask the user. Never write over the backups.

## After the test

The flash slot holds the Wi-Fi password in clear (config sector `0xD8000`). Erase or overwrite that sector (or restore the backup) when the test is over, delete `scratch/m79/slot.bin` and `wifi.txt` copies, and change the test network password.

## Results

| Step | Image | Bytes | SHA-256 | Result |
| --- | --- | ---: | --- | --- |
| a | flasher-dry.app |  |  |  |
| b | slot.bin |  |  |  |
| b | MB uboot.boot |  |  |  |
| c | firmware |  |  |  |
