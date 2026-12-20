# Host end-to-end flasher sim

MB load -> flasher -> upload -> write over a synthetic 1 MiB NOR. No sockets, windows, device, binaries or real firmware. Inputs come from `../phase3/fixture.py`.

```sh
python3 -B wifi/sim-flasher-e2e/run.py            # from experiments/fm1-ram-portal/, ~2 s
E2E_FULL=1 python3 -B wifi/sim-flasher-e2e/run.py # power cut at every erase/program, ~40 s
```

`nor.rs` is a full-array NOR (1->0 programs, 4 KiB erase, torn erase and program on power loss, flipped-bit program). Unlike `phase3/sim.rs` it does not hide the MB or slots, so a stray write fails the comparison. Tests assert MB and slot bytes unchanged, every write inside `[0x4000, 0x93000)`, and the exact final array against the oracle.

Covered: happy path and idempotent re-upload; damaged MB never boots; 15 fixture cases, bit flips, wrong board (identity markers and JEDEC/capacity), truncated, extra byte, 3 MiB oversize all rejected with the array untouched and no stale plan; key, order, changed and short sector misuse; dropped connection and a stalled request dropped by the injected clock; readback mismatch; power loss at each operation (sampled sectors 0, 1, 70, 141, 142 by default) followed by reboot (RAM state gone) and a full re-upload that matches the oracle; lost final acknowledgement.

## Real and stubbed

- Real (part 1): `../m79-flasher/guard.rs` and `receiver.rs` (guard, dry run, key and board checks, routes, replies with `dry`/`erased`/`denied`) over phase3's session and engine. `e2e.rs` supplies only the `mode` module and a shared handle to the NOR so faults can be injected.
- Extra checks for part 1: dry run never writes, guard refuses MB, flasher slot `[0xB9000,0xD9000)`, wrapped addresses and the first sector past the window, wrong board (`chip_ok` false), default key `00000000` refused (403), a competing request gets 409 without resetting the owner's timeout.
- Real (part 2): the MB's WIFI loader `../m79-mb-wifi-menu/overlay/rust/src/wifi.rs` and its constants `wifi_slot.rs` (`SLOT`, `SLOT_SIZE`, `APP_RAM`), over small shims for the upstream crate's `formats` and `hw`. `boot_mb` checks a synthetic MB, then runs `wifi::load` (bounds, APP1 trailer, CRC-16, SHA-256 against a pin) on the NOR into a RAM buffer. The synthetic flasher image (20,001 B) sits at `SLOT`; its pin is computed as `wifi_slot.py pin` would. Every reboot after a power cut goes through it, so a flasher write that damaged the slot would fail the run.
- Checks: the committed `PIN_LEN = 0` refuses (`NotPinned`); a flipped body byte gives `Crc`; a flipped byte with the CRC repaired gives `Digest`; bad trailer magic, board or format, and an erased slot give `Trailer`; pinned lengths 0, 15 and over `SLOT_SIZE` are refused; `SLOT`/`SLOT_SIZE` equal part 1's `FLASHER_SLOT` and the target window ends below it.
- Not run here: the upstream boot simulator (`boot_sim`, menu, call spy, the stock-dump tests). That stays covered by part 2's own tests. Nothing models the menu or the app call.

## Config record (slot tail `[0xD8000, 0xD9000)`)

A synthetic Wi-Fi config sector (built here from the layout table in `m79-flasher/config.rs`, never from a real `wifi.txt`) sits after the pinned app. Asserted: MB still loads the app with the trailing data; the flasher parses the record with the real `config::parse`; the sector is byte-identical after uploads and after power cuts at every sampled op (`assert_config_sector_untouched`); 19 corrupt variants (erased, bit flips across the record, valid-CRC but invalid content such as version 2, empty or long SSID, short password, control character) give `None`, meaning fall back, while MB load and upload still work; `wifi_config.py --app` produces the same 128 KiB slot image as the sim's NOR window; an open network record parses; `session_key::fill` gives 8 base64url characters and refuses a dead RNG. The fallback itself (launch.py-patched values, on-screen typing) is app UI, not modelled.

## Engine and package layouts

`install` is `../m79-flasher/engine.rs` (the flasher's own engine, accepting the real Sleep 3 container). Both layouts run: phase3's single-member fixture and `../m79-flasher/fixture_real.py` (identity `FM-1_8600`, flash.bin plus ota.bin, 616,895 B, synthetic bytes). For the real layout: install changes only the window (ota.bin never reaches flash), all 22 defect cases are rejected with no flash access and no stale plan, a flipped last ota.bin byte is caught by the preflight, power cuts at sampled ops recover by re-upload, and uploading the other layout after one install is a no-op.
