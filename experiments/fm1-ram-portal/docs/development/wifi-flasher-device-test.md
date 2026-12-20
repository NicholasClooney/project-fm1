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
2. Confirm with the user again. Two writes in this order, each separately confirmed: **slot first, then MB** (an MB without a slot shows `BAD SLOT` by design). Route verified by the researcher in M-Flasher 0.13.0 source; M-Flasher has no arbitrary-range write (commands: find, download-mode, restart, info, backup, restore, firmware, bootloader, run-ram), and `run-ram` cannot erase or write flash.
   - **Slot, via `restore` of a patched full image (recommended):**
     1. Take a fresh full backup right before (and the Wi-Fi backup compare above). Keep the unit idle: `restore` reverts any flash change made since the backup.
     2. Copy the backup `.bin` to a **new name with no sibling `.json`** (a `.json` with a SHA-256 must match the file, so the patched copy would be refused), in gitignored `scratch/`, mode 600 (it will contain the password). Patch `scratch/m79/slot.bin` (131,072 B) in at `0xB9000`; the file stays exactly 1,048,576 B.
     3. Plan first, **without `--yes`**: `/Applications/M-Flasher.app/Contents/MacOS/M-Flasher restore PATCHED.bin --keep-bootloader --backup-dir DIR`. It diffs the image against live flash per 4 KiB sector and prints `Writes N sectors (X KiB): <ranges>` before asking for `yes`. Expect at most 32 sectors, all inside `0xB9000` to `0xD8FFF`, and no factory or different-unit warning. Anything else: answer anything but `yes` and **stop**.
     4. Re-run and type `yes`. It saves its own recovery backup of the whole flash first (default `~/Documents/M-Flasher/backups`), erases and writes only the differing sectors, verifies (chip CRC32 or read-back, one retry).
     5. Read back (backup again) and diff against the pre-write backup: only `[0xB9000, 0xD9000)` may differ.
     `--keep-bootloader` removes `[0, 0x4000)` from the allowed ranges; without it the boot area is overwritten from the image. The factory `KEY_MAC` at `[0xFF000, 0x100000)` is untouched on the same unit. Power loss mid-write leaves a partial slot, harmless before the MB write (the stock MB ignores it): re-run `restore`.
   - **MB, after the slot:** `/Applications/M-Flasher.app/Contents/MacOS/M-Flasher bootloader --file scratch/m79/mb/uboot.boot` (documented for a `uboot.boot`, see the [m-bootloader README](../../wifi/m-apps/m-bootloader/README.md#install); writes only the boot area and keeps the chip-key record). Not yet run with a locally built `uboot.boot`.
   - Not recommended: writing the slot from a RAM app (our flasher forbids the slot by design; it would need a new build).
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
5. Stop if: the `restore` plan lists a sector outside `[0xB9000, 0xD9000)`, a factory or different-unit warning, or any verify failure; any refusal text above, the MB does not reach the menu, the WIFI item is missing, the slot read back via the Wi-Fi backup differs from `slot.bin`, Tidepool or saves changed, any sector differs from the backup outside the two written ranges (boot area, slot).

## Step (c): flash one real firmware over Wi-Fi

1. Confirm with the user. Use one known-good firmware package already restorable from the backup.
   **Checked on the real Sleep 3 package** (`Tidepool-BT-Sleep3.fwsc` from the local `Tidepool-BT-Sleep3.zip`, not in the public Hub catalog; SHA-256 `05e7799f...9f465a`, 616,895 B, equal to the analyzer profile): matches the profile hash, identity `FM-1_8600`, a 20 B prefix, member `flash.bin` raw at `0x400`, length `0x93000` (first written sector at file offset `0x4414`). **Differs from the flasher's assumptions:** identity is `FM-1_8600`, not `FM-1_015`; there is a second member `ota.bin` (type `0x64`, `0x93400`, `0x35ab` B), so not "exactly one member"; total file is 616,895 B, not `0x414 + 0x93000` = 603,156 B. The device engine (`wifi/phase3/core.rs`) refuses all three, so **this package would be rejected on the device until the flasher is changed**. Do not start step (c) before that is resolved (reported to part 1).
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
