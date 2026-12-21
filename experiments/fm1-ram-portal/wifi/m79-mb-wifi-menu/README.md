# M79 modded MB: the WIFI menu item

The FM-1 bootloader (m-bootloader v3.1, [f71b87f](https://github.com/jvitkauskas/m-bootloader/tree/f71b87f2ff37ac857344f54b6c887e8ac5827985)) with one more menu item, **WIFI**. It copies the Wi-Fi flasher app (an APP1 file) from a fixed NOR slot to RAM `0x01C30000`, checks it, and runs it. Design: step 3 of [tidepool-wifi-loader](../../docs/development/wifi-flasher-v1.md). Written and tested offline only: nothing here was run on a device, and nothing flashes.

This is not a copy of m-bootloader. `wifi/m-apps/m-bootloader` is the older 3.0 tree and is left alone. Here are a patch and an overlay for upstream v3.1, which `build.sh` fetches into the gitignored `scratch/m79-mb-wifi`.

| Path | What |
|---|---|
| `wifi-menu.patch` | edits to upstream files: `boot.rs` (menu item and run), `lib.rs`, `Makefile`, and the boot simulator's tests |
| `overlay/rust/src/wifi_slot.rs` | **the one place** for the slot offset, its size and the pin (length and SHA-256) |
| `overlay/rust/src/wifi.rs` | the loader: bounds, trailer, copy, CRC, SHA-256 |
| `overlay/tools/wifi_slot.py` | reads `wifi_slot.rs` for the installer, tests and tools; `pin <app.bin>` writes the pin |
| `overlay/rust/tests/wifi_load.rs`, `overlay/tests/wifi_slot_test.py` | host tests |
| `macos-host-tests.*` | optional shim to run the simulator tests on an Apple Silicon Mac (x86_64 under Rosetta); upstream's tests assume Linux |
| `build.sh` | `size`, `pin <app.bin>`, `test`, `test-mac` |

## The slot

No header, directory or pointer: the raw APP1 file at a fixed offset.

| | |
|---|---|
| Offset | `0xB9000` (sector aligned), window `[0xB9000, 0xD9000)`, 128 KiB, the flasher's own slot (part 1's guard forbids writing it) |
| Size | 16 B to 131,072 B, trailer included |
| File | the flasher app as `m-apps` builds it for `0x01C30000`, ending in the 8-byte APP1 trailer: `APP1`, CRC-16/XMODEM of all bytes before the trailer (u16 LE), board `1`, format `1`, as for MIDI RUN (SPEC §11.8) |
| Pin | `PIN_LEN` and `PIN_SHA256` in `wifi_slot.rs`, compiled into the boot. A different app is a different pin and a new boot build |

`PIN_LEN = 0` (the committed state) pins nothing: the item is there but refuses with `WIFI NOT PINNED`. A release build runs `wifi_slot.py pin <app.bin>` first.

## What the item does

On the FM-1 only, last in the menu (so no other item moves), also when the app does not mount. Stage 0 is untouched: REC still goes to the ROM first. Pressing it:

1. Bounds before any read: pinned length 16 to 131,072, inside the flash and the RAM window.
2. Reads the last 8 bytes: `APP1`, board 1, format 1.
3. Reads the whole file to `0x01C30000` and checks the RAM copy: its trailer equals the first one, the CRC-16, then the SHA-256 against the pin. CRC alone is no proof of origin; the pin is.
4. Syncs the CPU and calls byte zero with LSB 60 MHz, as `mu_start_app` does, with no USB involved.
5. When the app returns: flash interface and panel set up again, reason `WIFI APP EXITED`, back in the menu.

A refusal shows its reason (`WIFI NOT PINNED`, `BAD SLOT`, `READ ERROR`, `NOT AN APP`, `BAD CRC`, `NOT TRUSTED`) and stays in the menu with nothing written or reset. There is no retry: one press, one attempt. The flash is never written. (Not covered here: the app crashing or hanging, whose recovery is the kit's crash guard and the ROM escape.)

## Size

FM-1 packed boot (stage 0 plus stage 1, 16-byte BANKCB wrapper outside), measured with pi32v2 LLVM 23.1.6-2, Rust 1.100.0-1, Upkr a9e56d9 `-9 -p 2`:

| Build | Payload | Budget 16,112 B |
|---|---|---|
| v3.1 as released (reproduced) | 14,149 B | 1,963 B left |
| WIFI item, any non-zero pin | 15,130 B (+981) | **982 B left** |
| WIFI item, committed unpinned state | 14,184 B (+35) | the loader is dead code until a pin is set, so this figure is not the one to plan with |

The SMK-37 build is unchanged (the item is `not(smk)`). `make all` passes upstream's build checks (stage RAM bounds, link map) on both boards.

## Run it

```sh
# Needs the pi32v2 LLVM and Rust (TOOLCHAIN, PI32V2_RUST) and upkr a9e56d9 (UPKR) as in upstream's README.
sh build.sh size                      # packed size against the budget
sh build.sh pin path/to/flasher.bin   # same, with that APP1 file pinned
sh build.sh test                      # Linux: make test
sh build.sh test-mac                  # Apple Silicon Mac: the simulator sets through Rosetta
```

On macOS upstream's Makefile also needs a `stat` that accepts `-c%s` on the `PATH`.

## Tests

- `rust/tests/wifi_load.rs` (host): SHA-256 against known digests incl. the padding edges and one million `a`; `load` on a memory flash: good files of 16, 17, 4,099 and 131,072 B, not pinned, bounds checked before any read, trailer magic, board and format, a trailer that changes between reads, CRC, digest, read faults.
- `boot.rs` `t_wifi_menu` (boot simulator, FM-1, synthetic NOR, a call spy at the app's entry): the item is last and a full slot changes nothing at boot (no update request); a good file arrives byte for byte at `0x01C30000`, is called once with 60 MHz, zero flash writes, the panel is back (also when the app switched it off), `WIFI APP EXITED`, no second run; each refusal stays in the menu with zero calls, writes, resets and exactly one pin lookup; a second press is a second attempt, never an automatic one; DOWNLOAD MODE still works after a refusal.
- The simulator tests that need the private flash dumps (`fm1-stock.bin`) did not run here. Their menu expectations were updated for the FM-1's extra last item (`T_LAST_ITEM`, the wrap-around cases) and are unverified.
- Not covered: the real SPI flash read, the real call and return on hardware, the LSB clock the app finds, and the flasher app's own linking for `0x01C30000`.

## Candidate slots (M81)

`SLOTS` in `wifi_slot.rs` lists sector indices (`0xB9`, `0xBD`, `0xCC`, `0xCE`); `load` runs the first candidate whose file passes the trailer, CRC and the one pin, so the flasher can sit in the slot of the firmware it just flashed. Cost +62 B (15,050 B, 1,062 B left, LLVM 23.1.8-1). See the [decision](../../docs/decisions/2026-12-21-flasher-self-preserve.md).
