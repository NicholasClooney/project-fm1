# FM1 firmware backup options

Researched 2026-12-18. Status: concluded (desk research only, no device touched).

**Summary:** Before risky SysEx experiments, take a full 1 MiB flash backup with MvaveFM1Unbricker's `backup` (or M-Flasher). Both use the stock firmware's "soft key" SysEx to enter the chip's ROM download mode, then read the flash twice and compare. This holds firmware, presets, songs and settings in one file. Our own MIDI code cannot read firmware back: stock firmware has no dump command. Stock firmware has no known bulk-dump request for presets either.

**Question:** How do we back up the stock firmware and user data on the FM1 before experimenting, without risking the unit?

**Constraints:** macOS host. Stock firmware, likely V15 (unconfirmed). BLE MIDI paired, USB available. Research only.

**Assumptions:** The unit is a retail FM1 with stock bootloader. The community tools' claims are accurate; none were run here. Whether the unit really is V15 is unconfirmed (V16 exists: see below).

## Findings

Sources: [FM-1-RE](https://github.com/AL-255/FM-1-RE) (cloned, read only), [fm1-dev wiki](https://fm1-dev.github.io/wiki/) pages Recovery, MIDI-and-USB, Bluetooth-and-WiFi, Flash-Storage, Update-Protocol-and-Installers, Boot-Chain-and-Bootloaders, Tools, and the tool READMEs. Wiki claims are community-sourced and tagged by the wiki itself as HW/RE/CODE/unverified.

### 1. Ways to get the stock firmware

| Way | Needs | Read-only? | Brick risk | Evidence |
|---|---|---|---|---|
| (a) Official update image (`.fwsc`) | M-VAVE's M-UPGRADE bundle (Windows/macOS). Download page not verified: reports point to m-vave.com/product?id=fm-1 and m-vave.com/download. Official download now serves V16 (since 2026-10-21). V15 is kept in M-VAVE's FM1 Open repository. | Yes (a download) | None | [Update-Protocol](https://fm1-dev.github.io/wiki/Update-Protocol-and-Installers.html); FM-1-RE keeps V13/V14 `.fwsc` in `firmware-images/` |
| (b) Read-back over USB via ROM download mode | Soft key SysEx, then a tool: MvaveFM1Unbricker `backup`, M-Flasher backup, jl-uboot-tool | Reading is. Entering the mode resets the unit but writes nothing. | Low. Main risk is leaving the unit in download mode; power-cycle fixes it. Never run `restore`/`full-restore`/`repair-settings`. | [Unbricker README](https://github.com/Quixotic7/MvaveFM1Unbricker), [M-Flasher](https://github.com/jvitkauskas/m-flasher), [Recovery](https://fm1-dev.github.io/wiki/Recovery.html) |
| (b2) Read-back over MIDI via m-bootloader | Requires replacing the stock bootloader | Read commands are, install is not | **Do not**: needs a write to the boot area | [Update-Protocol](https://fm1-dev.github.io/wiki/Update-Protocol-and-Installers.html) |
| (c) Flash chip dump (SOIC-8 clip) | Opening the unit, clip, programmer | Yes, in principle | Low if powered off and clipped correctly; not verified for this board | [Flash-Storage](https://fm1-dev.github.io/wiki/Flash-Storage.html) (SOIC-8 part) |
| (c2) SWD/JTAG | Nothing documented | n/a | n/a | The wiki Recovery page does not cover SWD. FM-1-RE found no SWD/JTAG or console path: [debug-surfaces.md](https://github.com/AL-255/FM-1-RE/blob/main/analysis/device/debug-surfaces.md) |

FM-1-RE did not dump firmware from a device. It obtained V13/V14 from the vendor update bundles and decrypted them offline (`firmware-images/README.md`). Its `TODO_aug2.md` still lists "obtain a complete stock flash dump on recoverable hardware" as open (P0, line ~272).

### 2. Can our own MIDI/USB code read firmware or flash?

Not on stock firmware, as far as the RE work shows.

- The stock update protocol is host-to-device only: the device pulls package data from the host. Its commands are `0x11` (identity handshake) and `0x30` (read request: the device asks the host for data). Source: [Update-Protocol](https://fm1-dev.github.io/wiki/Update-Protocol-and-Installers.html); `docs/io/11-ota-protocol.md` and `tools/fm1_ota.py` in FM-1-RE (`parse_request`, `build_response`, line ~84-120). Nothing there reads flash out of the device.
- FM-1-RE's SDK `new_cfg_tool.c` protocol (`5A AA A5`, CRC16, USB CDC) has flash erase `0x24`, write `0x25`, read `0x27`, and MaskROM entry `0x26`. It is absent from stock V13/V14 and stock USB has no CDC interface (`docs/io/11-ota-protocol.md` ~lines 143-148; `analysis/device/debug-surfaces.md` ~lines 165-180). So no stock read command exists.
- The only read commands found are in community m-bootloader (`0x23` raw flash read up to 512 bytes, `0x24` CRC-32), which we would have to install first (a write).

**Never send** (all on stock V15 unless noted):

- `F0 22 24 35 7F F7`: starts an M-UPGRADE session; the unit then stages an update loader and may erase/write flash. Do not send it outside a real, intended update.
- Any update-loader command `0x21` (erases a flash sector with no check on some stock versions), and "guessed" commands `33-36` and `48` (FM-1-RE warns these must not be sent to the only recoverable device).
- `fm1_ota.py flash`, `serve`, or anything in M-Flasher/Unbricker that writes: `restore`, `full-restore`, `repair-settings`, `--force-write`, `--i-know`.
- `F0 22 24 35 7E F7` (restart, m-bootloader only) is harmless on stock but unverified.

Safe-ish: `F0 22 24 35 7D F7` ("soft key") enters ROM download mode and resets. It writes nothing, but it is a mode switch, so only send it through the backup tool, with the intent to run `backup` immediately. Tagged [HW] [?] in the wiki.

### 3. Presets and settings over MIDI

- Stock firmware answers Yamaha DX7 voice and bank SysEx (`F0 43 0n ...`) and single-parameter change (`F0 43 10 ...`), tagged [RE] on the [MIDI-and-USB](https://fm1-dev.github.io/wiki/MIDI-and-USB.html) page. The page does not document a bulk dump request, and I found no source showing one works. A DX7 dump request (`F0 43 2n ...`) is untested here. It would be read-only by design, but it is a guess about firmware behavior, so try it only after the flash backup exists.
- Songs, sounds and settings are in the flash, so the flash backup captures them (the wiki warns dumps contain private data). Layout (stock): boot `0x0-0x4000`, firmware `0x4000-0x93000`, VM config `0x93000-0xE9000`, BTIF `0xE9000-0xEA000`, USR user patches `0xEA000-0xFC000`, unit key `0xFF000-0x100000` ([Flash-Storage](https://fm1-dev.github.io/wiki/Flash-Storage.html)).

### 4. MCU and flash

- MCU: JieLi AC791N (WL82 family), pi32v2 CPU, code runs in place from flash at `0x02000000`. Evidence: decrypted package product ID `AC791N_STORY`, SDK SPL match (`TODO_aug2.md`). The `JL-BR22` string is not the SoC.
- ROM download mode appears on USB as `4C4A:8057`, a disk named `WL82 UBOOT1.00` (Unbricker README; wiki shows "WL80UBOOT1.00").
- Flash: one 1 MiB SPI NOR, SOIC-8. Puya `856014` is common; some units have UC25HQ80 (`B36014`), less tested.
- Readout protection: not documented. Tools read the whole flash in download mode, so the stock ROM mode does not appear to block reads. The wiki notes XIP reads are decrypted on the fly, and FM-1-RE notes a per-chip OTP key for encrypted regions, so a raw SPI chip dump (c) may not be directly usable without that key. Unknown.
- Unit-specific data lives above `0x93000` (Bluetooth address and keys, `key_mac`). Do not restore another unit's dump onto a unit.

### 5. Version note

The wiki warns that going from V16 back to V15 can garble presets and pitch. Keep a backup made before any V16 install. Identify the version first (the update handshake identity shows `FM-1_0xx`, but do not run it just to check; use the device's own display or M-UPGRADE).

## Conclusion

The safest backup is (b): soft key, then a double-read flash dump with MvaveFM1Unbricker, with USB-C straight to the Mac (no hub). Confidence: medium. It rests on community reports; the Unbricker author says `info`, `backup` and `restore` were tested on an Apple-silicon Mac, and no one here has run it. Unknown: whether our unit's stock bootloader answers the soft key (wiki: stock FM-1 015 does), flash chip variant, readout protection, and whether M-VAVE's current firmware changed this.

**Recommended steps:**

1. Confirm the unit's firmware version from its display or menu. Do not update.
2. Download the official update image for the same version as a fallback (a). If it is V16 only and the unit is V15, the V15 file comes from M-VAVE's FM1 Open repository. Verify the SHA-256 and store it.
3. User: power the FM1 normally, connect USB-C directly to the Mac (data cable, no hub), unpair or ignore BLE, and close all MIDI apps.
4. Read the Unbricker README and source first (it needs `sudo` and a Python venv; `setup` installs `python-rtmidi`). Review which subcommands write, and run only `find`/`info`, `softkey`, `backup`.
5. Run `sudo -v`, then `softkey` and immediately `backup <dir>` (ROM mode lasts about 30 s on macOS). If macOS asks about the disk, click Ignore, never Initialize.
6. Verify: the tool compares two full reads. Record the sha256 and size (must be 1048576 bytes). Make a second copy outside the repo (dumps contain private data: do not commit).
7. Power-cycle the unit and confirm it boots normally.
8. Only then try read-only SysEx probes (DX7 dump request), logging all traffic. Never send the `F0 22 24 35 7F F7` upgrade or any `0x21`/`0x24`/`0x25`/`0x26` style command.

**By hand:** USB-C data cable to the Mac, power-cycle the unit (after backup, or to leave download mode), and check the firmware version. If the soft key does not work: hold OCT-, OCT+ and HOME for 5 s, then power on holding OCT- (varies by firmware). If nothing appears on USB, stop. Recovery would then need a USB_KEY dongle (FM-1 Transporter) or a second working FM1 with M-Unbricker, which is a wiki claim to verify before relying on it.

**Outcome:** Nothing yet. Next: main decides whether to run the backup; add an idea or decision once done.
