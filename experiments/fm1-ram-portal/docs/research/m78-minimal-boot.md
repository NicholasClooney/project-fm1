# M78 minimal boot: variant E build, RAM test and audit

Variant E reproduces at **16,112 B packed, room 0** as real, tracked code. A RAM test image for `m-flasher run-ram`
exists and passes its host tests, but it has **no radio**: it proves the ROM entry, the screen, the stage's ATT code and
SHA-256 on the chip, not advertising. Nothing has run on a device. Sources: [m78-minimal-boot](../../ble-boot/m78-minimal-boot/README.md).

## Findings that change the plan

- **No physical BLE packet backend exists in the repo.** [M68 radio](../../ble-boot/m68-peripheral/radio/radio.c) `m68_radio_tx/rx`
  are stubs that return 0; `ll.c` is a software LL model; the M59 RF program is a partial offline reconstruction
  ([claims no radio readiness](../../ble-boot/m59-rf/README.md)). The WL82 engine does LL timing, hopping and ACK in
  hardware ([M74](wl82-rf-hardware.md)), so a real backend replaces `ll.c` and E's 16,112 B no longer applies as measured.
  The Sleep3 `ble_hw_wl82.c` (1,242 lines, run on a real FM-1) is the reference; a polling port plus RF bring-up
  is a new mission and cannot be verified offline.
- **E cannot be written from a Mac.** E keeps only handle 3 writes. CoreBluetooth and bleak write only to discovered
  characteristics. The RAM build adds the least GATT (primary service, one characteristic) and a local name.
- **No host BLE app existed** (`central.c` and the virtual central are simulations); `host/send.py` is the one now.

## Numbers

| Link | Raw | Packed | vs 16,112 |
|---|---:|---:|---:|
| E, 16 KiB boot-area link (reproduced) | 18,240 | 15,580 stream + 532 prefix = **16,112** | room 0 |
| E + GATT discovery | 18,436 | 16,306 | over 194 |
| E + discovery + local name | 18,444 | 16,315 | over 203 |
| RAM test image at 0x01C30000 | 2,668 B image | n/a | .bss 1,136 B, stacks 5,120 B, ends 0x01C322E0 (limit 0x01C7FD80) |

The 532 B prefix is the M73 estimate. Zero room means one byte of prefix error does not fit.

## Audit: no flash erase or write path

[audit.py](../../ble-boot/m78-minimal-boot/audit.py) (static, offline) checks:

- `stage/nor.c` sends only read-only flash commands: 0x03 READ, 0x05 and 0x35 status reads, 0x6B quad read, 0x9F ID. No
  program, erase, write-enable or status-write opcode appears, and the SPI data register is written at exactly two places.
  `local()` therefore reads NOR only; SFC and decrypt registers are configured for a read-only mapped window.
- The **RAM image links none of `nor.c`, `boot.c`, `board.c`**, has no `local`, `jump`, `open_flash`, `map_flash`, `bridge_*`
  symbol, no indirect call, and no immediate in the SPI0, SFC, DMA mux, CRC16 or clock register ranges. Its MMIO is
  SPI1 (LCD), GPIO C, IO mux 1 and the P33 watchdog-off write only. It never jumps into the installed app.

Limits: a static audit of source, link map and disassembly, not a proof. A computed address could in principle hit any
register. The RAM image has none (all stores use constants or the GPIO port formula with port 0 or 2).

## Tests (2026-12-20, offline)

- M78 host: 16 unit tests OK (chunking, SHA, retry with a fake transport; the sender's bytes through the stage's real ATT
  and SHA code under UBSan, duplicate, skipped and tampered chunks, wrong pin).
- M73 `test.sh`: PASS (M71 and M73 traces identical).
- M53 protocol `test.sh`: PASS. M53 boot `test.sh`: all synthetic cases pass, then `audit.py` fails one assertion that
  predates M78 (the depfile prints `\` line continuations that its dependency check does not strip). Not changed here.

## Open

The next step on hardware is [stage 1 of the device script](../../ble-boot/m78-minimal-boot/DEVICE-TEST.md). BLE advertising
needs the WL82 backend mission first; until then the sender times out by design.

## Size with a real BLE backend (estimate, 2026-12-20)

Estimate only: no port, no device, same toolchain as E (PI32v2 clang -Oz, LTO, `--gc-sections`, `joint.ld`, Upkr, 532 B prefix estimate). Sleep3 `ble_hw_wl82.c` is linked into E as one unit, reusing E's M59 `m61_rf` for RF start, with `BLE_DIAG=0` and `BLE_CENTRAL=0`.

| Step | Packed |
|---|---:|
| E (reproduced) | 16,112 |
| + `ble_hw_wl82.c` backend, marginal (raw +4,622) | +4,343 |
| + GATT discovery for the Mac | +194 |
| **Total** | **20,649** |
| vs the 16,112 B slot | **+4,537** |

- Already in E and not double counted: the M59 RF program, `m61_spi/poll/dma`, runtime, nor. The m68 `radio.c` stubs (88 B raw) were not removed, so the estimate is about 0.1 KB high.
- Using Sleep3's own `fm1_ble_rf_init` and RF tables instead of M59 adds 6.8 KB more. Keeping `BLE_DIAG=1` adds about 1.4 KB.
- Stubbed, so not costed: the six `ble_ll_hw_*` callbacks (about 80 B raw; the real link-layer glue joining `ll.c` to the hardware callbacks is the largest unknown), `fm1_fault`, vector stubs, and the 97 B trim scan in `ble_vm`.
- Extra RAM: about 1,984 B `.bss`, top 0x01C0870C, inside the 0x01C09400 limit.
- Caveat: compile, link and pack only. It does not show that M59's partial offline RF rebuild satisfies the driver.

**Verdict:** a real backend makes the boot image about 20.6 KB, 4.5 KB over the slot, so the zero-margin E route does not fit 16 KiB. The user has parked the standalone BLE boot.
