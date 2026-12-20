# M53 independent boot and BLE results

The uncompressed PI32v2 boot image leaves 12,208 bytes of the 16,112-byte payload budget. A complete BLE receiver has no size result yet. The [plan](../development/independent-boot-plan.md) keeps both host studies out of this link.

## Target build

| Boot measurement | Raw bytes including padding | Free bytes | With 16-byte BANKCB header | Exclusive end |
|---|---:|---:|---:|---:|
| First link | 3,832 | 12,280 | 3,848 | 0xFA8 |
| Audited link | 3,904 | 12,208 | 3,920 | 0xFF0 |

Both include a 46-byte entry gap and three trailing bytes. Directory tail checks and absolute PRCT handling contributed to the increase. BSS adds 288 bytes for 4,192 static bytes, plus 5,120 reserved for stacks. No unpacker was needed for this measurement.

The [boot build and audit](../../ble-boot/m53-boot/boot/README.md) link five original objects without MBL, fm1-base or SDK code. ELF, map, entry, bounds and both BANKCB CRC checks passed. The 36 host scenarios exercise a narrow profile with a fixed 96-byte configuration, one bank, quad mode already enabled, sorted files and blank trailing records. REC, failure and the PLAY placeholder select rescue. ROM state, IRQ handling, clock and key timing, DMA reachability and abort, XIP, stack peaks and reset behavior remain unverified on hardware.

## First round host studies

- [Radio](../../ble-boot/m53-boot/radio/README.md) passed eight tests including rejection at all 43 reset positions. Writes to reserved vectors including IRQ 29 and 45 and use of updater RAM [0xA800, 0x16800) remain blocked. Prove ownership, calibration, timing and DMA shutdown before target integration.
- [Virtual central](../../ble-boot/m53-boot/protocol/README.md) passed optimized and UBSan/bounds runs for 16, 65,537, 90,112 and 131,072 bytes. The largest used 8,192 writes. The single link uses fixed GATT and 32-bit offsets. A response confirms staging only. ASan stalled before main. Host Link size excludes storage and stack.

Neither study demonstrates phone interoperability, trusted handoff or execution. Measure the combined target only after the radio constraints are resolved.

## Second round

The [isolated protocol build](../../ble-boot/m53-boot/protocol/README.md) measures **2,615 bytes** on PI32v2 r3 at -Oz. The boot rebuild remains 3,904 bytes. Both links start at the same address. No combined image was built.

- All seven APIs remain reachable from runtime inputs. Text includes 2,288 bytes of protocol, 58 of runtime and 152 of entry code. Read-only data adds 117 bytes. Initialized data is empty.
- One alignment byte precedes 112 bytes of BSS including TX (29) and reassembly (27). Static analysis bounds synchronous stack use at 188 bytes without recursion or interrupts. Budget caller frames, input packets, exclusive staging (16–131,072 bytes), DMA and radio separately.
- Optimized and UBSan/bounds host tests passed with libc and local helpers, including buffer replacement, retry and conflict at offset 65,536, low-half alias rejection and shrinking after maximum size. ASan remains unresolved. Even an empty arm64 control timed out.

The [radio evidence review](../../ble-boot/m53-boot/radio/README.md) and 14 host tests leave four blockers. No documented alternative route for IRQ 29/45 was found. Masked polling lacks latching, buffer reuse and worst-case service guarantees. Calibration lacks bounded failure and per-unit settling evidence. Shutdown lacks independent DMA idle, RF power-down and reset isolation guarantees. The 1,508-byte candidate at [0x3060, 0x3644) clears the boot-only reservations arithmetically. DMA reachability remains unknown. Keep the retained vectors and updater window fenced.
