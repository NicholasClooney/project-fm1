# Wi-Fi flasher device test (three steps)

Run in order on the user's one FM-1, one step at a time. **Ask the user before each step and again before any write command; proceed only on their on-the-spot yes.** Stop on any stop condition, then follow Rescue. Design: [wifi-flasher-v1.md](wifi-flasher-v1.md). Decision: [standalone flasher](../decisions/2026-12-21-wifi-flasher-standalone.md). Use only the launcher `wifi/phase2/launch.py`.

## Before step (a)

All from the experiment root. Build outputs are gitignored.

1. Build the flasher app (command from part 1; TODO fill in the real build command and output path once it lands) and the images:
   `python3 tools/slot_image.py <flasher.app>` → `scratch/m79/slot.bin`
   `tools/mb_image.sh <modded MB tree>` → `scratch/m79/mb/`
2. Record each size and SHA-256 in the table at the end. Run the host tests of parts 1 to 3 first; stop if any fails.
3. Copy `wifi/portal/wifi.example.txt` to `wifi.txt` and fill in a separate WPA2 test SSID (never commit or share it). Phone and FM-1 on that network only.
4. `cp <flasher.app> wifi/phase2/recovery.app` (check first that none you need is overwritten), then `python3 wifi/phase2/launch.py wifi.txt`. Expect `APP1 and config valid. Dry run only.`

## Step (a): RAM run, dry run, no flash writes

1. FM-1 in DOWNLOAD MODE. Run `python3 wifi/phase2/launch.py wifi.txt --run`.
2. Expected: QR and IP on the FM-1 screen; phone opens the flasher page. Select a firmware and run the **dry run** (verify and plan only). Expect the planned sector list for the chosen firmware and a final "dry run, nothing written" result.
3. Stop if: no QR or "No session key", 403 after a fresh scan, any write button enabled without the dry-run flag, any flash write reported, screen hang over 60 s.
4. Exit with REC or power off. Normal reboot must show unchanged Tidepool and saves.

## Step (b): backup, then write the flasher slot and the modded MB

1. Full-chip backup through M-Flasher (download mode, exit the GUI afterwards) and through the Wi-Fi backup (`launch.py --run`, "read full flash"). Compare: the two 1,048,576 B files must be identical, with `FM1-Analyzer.html`. Keep the original `.bin` and `.json` with their SHA-256. **Stop if they differ or the backup is incomplete.**
2. Confirm with the user again. Then write, via M-Flasher only: the slot image `scratch/m79/slot.bin` at `0xB9000` and the modded MB package. TODO: exact M-Flasher commands for the slot write and the MB install (a `.fwsc` through M-UPGRADE vs the loader), to be filled from part 2 once its install route is settled. Do not improvise.
3. Expected: MB boots to its normal menu with the new flasher entry; Tidepool plays as before; saves intact. Select the flasher entry: QR screen, flasher page loads from the slot copy.
4. Stop if: the MB does not reach the menu, the entry is missing, the slot hash read back via the Wi-Fi backup differs from `slot.bin`, Tidepool or saves changed, any unexpected sector differs against the backup outside the two written ranges.

## Step (c): flash one real firmware over Wi-Fi

1. Confirm with the user. Use one known-good firmware package already restorable from the backup.
2. From the flasher page: upload, wait for verification, confirm the write. Expected: progress, per-sector verify, final "verified", reboot into the new firmware.
3. Check: boots, saves intact, flasher entry still works. Re-run the Wi-Fi backup and compare against the pre-write backup: only the firmware sectors differ.
4. Stop if: verify fails, power or Wi-Fi drops (do not retry blindly), a sector outside the target changes. Record the result, then add the version to the [support list](../decisions/2026-12-20-wifi-v1-support.md) only if the user confirms.

## Rescue

Hold REC at power-on to enter ROM download mode (independent of flash). Use M-Flasher to write back the step (b) backup `.bin` and `.json`, then power-cycle. If REC is not available, stop and ask the user. Never write over the backups.

## Results

| Step | Image | Bytes | SHA-256 | Result |
| --- | --- | ---: | --- | --- |
| a | flasher app |  |  |  |
| b | slot.bin |  |  |  |
| b | MB |  |  |  |
| c | firmware |  |  |  |
