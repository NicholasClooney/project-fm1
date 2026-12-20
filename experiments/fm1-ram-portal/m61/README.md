# M61 joint BLE sizing

The smallest full model exceeds the 16,112 B slot by **1,680 B** before a
real BLE link layer or hardware backend. Offline analysis only. Keep the
FM-1 off. Never load these outputs or execute received bytes.

## Joint measurements

PI32v2 r3 sizes in bytes. Both links retain the precompiled RF object.
The LTO build optimizes the other C inputs.

| Link | Raw | Packed | BSS | Packed over slot |
|---|---:|---:|---:|---:|
| full-mock | 20,532 | 18,016 | 1,656 | 1,904 |
| full-lto | 20,240 | 17,792 | 1,656 | 1,680 |

Packed includes the startup and decoder prefix, padding and stream.
For full-lto, keeping that source live with the expanded body and BSS
requires 17,792 + (20,240 − 160) + 1,656 = 39,528 B. The private
29,696 B region is **9,832 B short**. The separate 90,112 B staging
buffer cannot cover the gap. The full-mock static frame sum is 2,096 B.
It does not measure peak stack or bound the LTO build.

## Modules and limits

- [Joint link](link/README.md) measures M53 boot with a synthetic PLAY step, checks retained symbols and tests decompression on the host.
- [RF](rf/README.md) extends [M59](../m59/rf/README.md) with a group 10 reconstruction. Matching the read count leaves the actual write sequence unverified.
- [Radio I/O](io/README.md) retains separate SPI, polling and DMA models. No physical responder connects them to the RF mailbox.
- [Shutdown](shutdown/README.md) gates the [M57 receiver](../m53/staging/README.md) on synthetic evidence. Mode 5 leaves the synthesizer on. Only a spy records a successful handoff.

The [M58 observation protocol](../m53/irq-study/observations.md) still
requires independent evidence for interrupt ownership, service deadlines,
DMA visibility and bounded drain. RF power-off and safe recovery remain
unproven. No vector changes, updater window or flash writes are assumed.
