# The flasher keeps itself across a firmware flash (M81 part B)

Decision: the keep variants of the Wi-Fi flasher rewrite their own image into the slot `placements.json` gives for the firmware just flashed, verify it, and say so. MB scans a short list of candidate slots and runs the one that matches its pin. The default m79 build is unchanged (SHA dry `183eb92c…`, write `008b5c4b…`). Nothing here has run on a device.

## Rules

- **Lookup.** The device hashes the whole package with SHA-256 during `/check` and looks it up in `keep_table.rs`, made by `wifi/m79-flasher/keep_table.py` from `placements.json` for one variant (`unpacked` or `packed`). Only `status: ok` entries go in.
- **Refusal.** A package with no placement gets **409** and nothing is accepted, unless the request carries `X-FM1-Keep: lose` (the user accepted losing the flasher). The `/check` reply then has `"keep":1` (placed) or `"keep":0` (loss accepted).
- **Self-write.** After the last sector the reply gains `"kept":N`: `1` written and verified, `0` nothing (loss accepted), `2` write or verify failed (the firmware is complete, but the flasher is **not** safe: with slot `0xBD000` the first erase of the self-write destroys the old copy at `0xB9000`, so MB has nothing to run unless the new file was already whole; the USB MIDI reinstall is the way back, and a UI must treat `kept:2` as "reinstall needed"), `3` the image is not clean or the slot is refused. Replies stay within the 64 B JSON slot. The guard opens only the slot extent for this, and still forbids boot and the firmware range.
- **Config.** The Wi-Fi record (113 B) sits in the **last 128 B of the slot extent** (`slot + sectors*4096 - 128`), so the file must end 128 B before the extent. `sectors` in `placements.json` is the whole extent, config included. The packed file (about 54.6 KB) fits 14 sectors only this way. The app finds the record by the distinct slot ends in its table, then the legacy `0xD8000`.
- **Clean image.** The RAM image is not the pinned file: `.data` is mutated (Wi-Fi record, session key, launch words) and the APP1 trailer is zeroed by `app_start`. `keep_seal.py` therefore stores a copy of the built `.data` inside the file (`FM1-FIXUP`) and forces a word after `FM1-SEAL` so that the CRC-32 of the body is `0x4b314d46`. The app puts `.data` back, skips the 32-byte request record, and refuses (`kept:3`) unless the CRC-32 matches. It then writes body, a fresh trailer and the config tail, and reads each sector back. `build_keep.py` also moves `SERVER` into `.bss` (m80's `server_bss`) and checks the restore offline.
- **Reinstall request** (part C, `wifi/m81-usbmidi`): the built app has the tag `FM1-REINSTALL-V1` once, then 16 zero bytes, in `.data`. The layout is accepted as agreed (slot u32, sectors u8, variant u8, CRC-32). The app accepts it only when variant and sectors match the build and the slot is in its table, writes only that extent, and shows the result.
- **MB.** `wifi_slot.rs` gains `SLOTS: [u8; 4] = [0xB9, 0xBD, 0xCC, 0xCE]` (sector indices, `address >> 12`; the first is the old fixed slot). `wifi.rs::load` tries each and runs the first whose trailer, CRC-16 and SHA-256 pass the single pin, so a stale copy is never run. Cost: **+62 B** (14,988 → 15,050 B with the 93,024 B keep app pinned, **1,062 B left** of 16,112; same toolchain, LLVM 23.1.8-1 and Rust 1.100.1-1). The m79 figure of 982 B left was measured with an older toolchain.

## Sizes (PI32v2 LLVM 23.1.8-1, Rust 1.100.1-1)

| Build | Bytes | Fits |
|---|---|---|
| default write (m79) | 94,312 | the old 128 KiB slot |
| keep unpacked, write | 93,024 | 31 sectors minus 128 B (126,848 B) |
| keep unpacked, dry | 93,252 | same |

## Known limits and risks

- **Packed variant is not built.** After the M80 stub unpacks, the compressed bytes are gone from RAM, so the app cannot copy itself. Options: MB passes slot and sectors in `r1` and the app reads its packed file from flash (needs a call-convention change and a `start.S` patch), or the packer keeps the pack. MIDI RUN of a packed file is also blocked: the pack (about 54 KB) does not fit the free RAM (43 to 47 KB). Both need a decision. `keep_table.py` and the MB candidates already support packed slots.
- **Power cut.** The unpacked slot `0xBD000` overlaps the old fixed slot `[0xB9000, 0xD9000)`, so a cut during the self-write can lose both copies. The file is written before the trailer is valid, a re-run repairs it, and the USB MIDI reinstall is the recovery.
- Only 4 of 530 versions have a placement today. Everything else is refused unless the user accepts the loss.
- **Wi-Fi record loss (sim finding, M81 part D).** The legacy record at `0xD8000` lies inside the new extent `[0xBD000, 0xDC000)` and is erased (sector 27) before the config tail (sector 30) is written. A self-write that fails at the tail leaves a whole file but no record, so the flasher falls back to on-screen entry; a reinstall over an erased extent has no record to copy either. See [sim README](../../wifi/sim-flasher-e2e/README.md#keep-sim-m81).
- Parts C and D must send `X-FM1-Keep: lose` when the user accepts the loss, and read `keep` and `kept`.

## Tests

`python3 -B wifi/m79-flasher/check.py` runs `tests_keep.rs` (15 host tests: SHA-256, the whole upload through the real receiver, refusal and acceptance of loss, power cuts at every operation, config tail, unclean image, reply size), `test_keep.py` and `build_keep.py --check`. MB: `sh build.sh test-mac` in `wifi/m79-mb-wifi-menu` (new `the_pinned_file_is_found_at_any_candidate_slot`).
