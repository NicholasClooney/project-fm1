# Wi-Fi flasher device test (three steps)

Run in order on the user's one FM-1, one step at a time. **Ask the user before each step and again before any write command; proceed only on their on-the-spot yes.** Stop on any stop condition, then follow Rescue. Design: [wifi-flasher-v1.md](wifi-flasher-v1.md). Decision: [standalone flasher](../decisions/2026-12-21-wifi-flasher-standalone.md). Use only the launcher `wifi/phase2/launch.py`.

## Before step (a)

All from the experiment root. Build outputs are gitignored.

1. Build both flasher apps and the images (toolchain as in [phase35](../../wifi/phase35/README.md): `TOOLCHAIN`, `PI32V2_RUST`):
   `python3 -B wifi/m79-flasher/build.py` → `scratch/m79-flasher/flasher-dry.app` (reads flash, writes nothing; step a)
   `python3 -B wifi/m79-flasher/build.py --write` → `scratch/m79-flasher/flasher-write.app` (writes only `[0x4000, 0x93000)`; goes into the slot)
   `python3 -B wifi/m79-flasher/build.py --check` (offline overlay and type check, no toolchain)
   `python3 tools/slot_image.py` → `scratch/m79/slot.bin` (the write app verbatim, padded with 0xFF to 128 KiB; it refuses an app that does not fit)
   `tools/mb_image.sh <modded MB tree>` → `scratch/m79/mb/` (TODO: modded MB from part 2 not landed yet)
2. Record each size and SHA-256 in the table at the end. Run `python3 -B wifi/m79-flasher/check.py` and the host tests of parts 2 and 3 first; stop if any fails. Check the firmware package for step (c) now: `python3 -B wifi/m79-flasher/inspect_pkg.py PACKAGE.fwsc` must show the known Sleep 3 SHA-256 and a sector plan inside `[0x4000, 0x93000)`.
3. Copy `wifi/portal/wifi.example.txt` to `wifi.txt` and fill in a separate WPA2 test SSID (never commit or share it). Phone and FM-1 on that network only.
4. `cp scratch/m79-flasher/flasher-dry.app wifi/phase2/recovery.app` (gitignored; check first that no `recovery.app` you need is overwritten), then `python3 wifi/phase2/launch.py wifi.txt`. Expect `APP1 and config valid. Dry run only.`

## Step (a): RAM run, dry run, no flash writes

1. FM-1 in DOWNLOAD MODE. Run `python3 wifi/phase2/launch.py wifi.txt --run`.
2. Expected: QR and IP on the FM-1 screen; phone opens the flasher page. The page banner and every reply say dry (`"dry":true`). Select a firmware package and run it: `/check`, then each sector answered `dry`. Expect the planned sector list for the chosen firmware and a final "dry run, nothing written" result.
3. Stop if: no QR or "No session key", 403 after a fresh scan, a reply with `"dry":false`, any `erased` or `denied` count above zero, any flash write reported, screen hang over 60 s.
4. Exit with REC or power off. Normal reboot must show unchanged Tidepool and saves.

## Step (b): backup, then write the flasher slot and the modded MB

1. Full-chip backup through M-Flasher (download mode, exit the GUI afterwards) and through the Wi-Fi backup (`launch.py --run`, "read full flash"). Compare: the two 1,048,576 B files must be identical, with `FM1-Analyzer.html`. Keep the original `.bin` and `.json` with their SHA-256. **Stop if they differ or the backup is incomplete.**
2. Confirm with the user again. Then write, via M-Flasher only: the slot image `scratch/m79/slot.bin` (built from `flasher-write.app`) at `0xB9000` and the modded MB package. TODO: exact M-Flasher commands for the slot write and the MB install (a `.fwsc` through M-UPGRADE vs the loader), to be filled from part 2 once its install route is settled. Do not improvise.
3. Expected: MB boots to its normal menu with the new flasher entry; Tidepool plays as before; saves intact. Select the flasher entry: QR screen, flasher page loads from the slot copy.
4. Stop if: the MB does not reach the menu, the entry is missing, the slot hash read back via the Wi-Fi backup differs from `slot.bin`, Tidepool or saves changed, any unexpected sector differs against the backup outside the two written ranges.

## Step (c): flash one real firmware over Wi-Fi

1. Confirm with the user. Use one known-good firmware package already restorable from the backup.
2. From the flasher page (the write build, started from the new MB menu entry): upload the package, wait for `/check`, then the sectors run. Only `[0x4000, 0x93000)` can be written; the guard refuses the MB area and the slot. Expected: progress, per-sector verify, final "verified", reboot into the new firmware.
3. Check: boots, saves intact, flasher entry still works. Re-run the Wi-Fi backup and compare against the pre-write backup: only the firmware sectors differ.
4. Stop if: verify fails, power or Wi-Fi drops (do not retry blindly), a sector outside the target changes. Record the result, then add the version to the [support list](../decisions/2026-12-20-wifi-v1-support.md) only if the user confirms.

## Rescue

Hold REC at power-on to enter ROM download mode (independent of flash). Use M-Flasher to write back the step (b) backup `.bin` and `.json`, then power-cycle. If REC is not available, stop and ask the user. Never write over the backups.

## Results

| Step | Image | Bytes | SHA-256 | Result |
| --- | --- | ---: | --- | --- |
| a | flasher-dry.app |  |  |  |
| b | slot.bin |  |  |  |
| b | MB |  |  |  |
| c | firmware |  |  |  |
