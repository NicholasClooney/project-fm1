# Host end-to-end flasher sim

MB load -> flasher -> upload -> write over a synthetic 1 MiB NOR. No sockets, windows, device, binaries or real firmware. Inputs come from `../phase3/fixture.py`.

```sh
python3 -B wifi/sim-flasher-e2e/run.py            # from experiments/fm1-ram-portal/, both sims, ~4 s
E2E_FULL=1 python3 -B wifi/sim-flasher-e2e/run.py # power cut at every erase/program, ~75 s
python3 -B wifi/sim-flasher-e2e/run.py keep       # only the M81 keep sim (e2e_keep.rs); `base` for e2e.rs
python3 -B wifi/sim-flasher-e2e/run.py keep power_cut   # extra arguments are test name filters
```

`run.py` builds in a temp dir and runs headless (no windows, no sockets). Two sims: `e2e.rs` (the default m79 flasher, below) and `e2e_keep.rs` (M81, [keep sim](#keep-sim-m81)).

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

## Keep sim (M81)

`e2e_keep.rs` covers the UNPACKED keep variant end to end. The packed variant is not built (open decision), so it is not covered. Needs `node` for the USB MIDI part (those tests skip without it). `run.py` first copies `recovery/hub/report/placements.json` with one placed entry's hash swapped for the synthetic Sleep 3-layout package's, and runs `keep_table.py` over it, so the table the flasher looks up is the real generator's output over the real slots (unpacked, 31 sectors, `0xBD000`).

Real: keep `receiver.keep.rs`, `guard.keep.rs`, `keep.rs` (hash, lookup, self-write, config tail, reinstall request parser), the phase3 engine, MB's `wifi.rs` with its four candidate slots, and `wifi/m81-usbmidi/reinstall.js` with m-unbricker's `Link`/`Unit`, run by `midi_reinstall.mjs` against a simulated MB MIDI mode (info 0x12, RUN 0x25, reads 0x30). Simulated: the flasher file (20,008 B sealed by `keep_seal.py`, with the `.data` changes a running app makes), the device's `keep_env` (`source`, `config`) and `reinstall` (same `keep::` calls and checks as `keep_env.rs::reinstall`). The NOR starts with the flasher at the old fixed slot `0xB9000`, its Wi-Fi record at `0xD8000`, and `[0xB9000, 0xDC000)` erased.

Covered:
- Table: slots come from the generator; MB `SLOTS == [0xB9, 0xBD, 0xCC, 0xCE]`.
- Placed firmware: after the last sector the flasher rewrites itself to `0xBD000`, the reply says `keep:1` then `kept:1`, the whole array equals the oracle (firmware window, new extent, Wi-Fi record in the last 128 B of the extent, nothing else), writes stay inside window and extent, replies fit 64 B, and after a power cycle MB runs the new copy and the Wi-Fi record is found.
- No placement: `/check` is 409 (also for `X-FM1-Keep: nothing`), nothing is written and no plan exists; with `X-FM1-Keep: lose` the firmware flashes with `keep:0`, `kept:0` and nothing above the window is touched; the flag is per check.
- A stalled `/check` dropped by the injected clock does not taint the next package hash.
- Failure: torn erase at the first, a later and the config-tail erase, and a program that stores a flipped bit (verify fails) give `kept:2` with the firmware complete.
- MB pin: each candidate alone; a stale well-formed copy (valid trailer and CRC, other SHA-256) or a damaged one is skipped and the next candidate that passes is run; the first good one wins; refusals (`Digest`, `Crc`, `Trailer`).
- USB MIDI reinstall: a firmware write that clears bits in the file, erases a file sector, erases the extent, or overwrites the trailer makes MB refuse; `reinstall.js` over the simulated 0x25 sends the patched file; the flasher writes itself back to the slot, MB runs it, only the extent changes, a second run changes nothing. The page refuses an unknown, an unsupported or a tag-less build before anything reaches 0x25. The flasher refuses (writes nothing) a missing or bad request, a slot not in its table, another variant or sector count, an unclean image and the wrong board.
- Power cut at every self-write operation (sampled by default): MB runs either the whole pinned file or refuses, never a partial; every refusal is recovered by the USB MIDI reinstall. A reinstall that loses power is repaired by running it again.

Findings (kept in the sim as assertions):
- **The old fixed slot does not survive a failed self-write.** The 31-sector extent at `0xBD000` overlaps the old file `[0xB9000, +20,008 B)`, so the first erase of the self-write destroys it. `kept:2` therefore means "no flasher MB can run", unless the new file was already whole (only the config tail failed). The USB MIDI reinstall is the way back. (The decision doc says "the old flasher is untouched"; that holds only when the first self-write operation never ran.) The device file is about 93 KB, so the overlap is larger there.
- **The Wi-Fi record is lost when the self-write fails after sector 27.** The legacy record at `0xD8000` lies inside the new extent and is erased before the tail (sector 30) is written, so a failure at the tail leaves a whole file but no record; the flasher falls back to on-screen entry. A reinstall over an erased extent has no record to copy for the same reason.
