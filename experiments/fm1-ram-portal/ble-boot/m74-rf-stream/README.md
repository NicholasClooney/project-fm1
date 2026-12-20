# M74 RF operation stream

**Still over the slot by 3,345 bytes.** Mask saves 376 packed bytes
against the reproduced M71 Both link. Even the stream alone is 2,813
bytes over 16,112. Offline sizing only. Keep the FM-1 off and never load
these ELFs. See [hardware reuse](../../docs/research/wl82-rf-hardware.md).

## Reproduce

At 21a6f1d in a fresh worktree, extract the read-only M71 input from the
repo root if absent. Leave it untracked.

```sh
git archive 0b4b6e2 experiments/fm1-ram-portal/m71 | tar xf -
```

From fm1-ram-portal run `sh ble-boot/m74-rf-stream/run.sh` with the local inputs and
environment described in [M71](../m71-play/README.md). It runs the host
suite, rebuilds [M66 RF](../m66-joint/rf/README.md), checks Both against M71's
expanded digest and packed length, and links each complete PLAY image.
Generated SDK derivatives stay private in ignored scratch with their
original notices.

## Encoding and checks

[The encoder](measure.py) starts with M61 ramp and window spans. Both
keeps the scaled address table and five shared helpers. Register opcodes
0–42 take a little-endian word and set the current index and captured
value. Only consecutive writes to the same register can use these forms.

| Opcode | Operation | Bit count | Mask count |
|---|---|---:|---:|
| 0–42 | Literal | 220 | 183 |
| 43 | Repeat | 167 | 167 |
| 64–95 | Toggle bit op & 31 | 135 | 135 |
| 96–127 | XOR next byte shifted left by op & 31 | 0 | 37 |

Recompute both ends of the replay interval and reject a dependent first
instruction. [The interpreter](decode.h) retains the captured word before
applying live calibration and bank patches. Every repeat still issues a
write. Only the pinned build-time program is supported. Its 4,491 bytes
become 3,283 or 3,172. No extra delta dictionary is needed.

Each sanitized host build matches all 2,704,248 ordered records (fault,
operation, key, value) byte for byte against M61's full reference with
the independent RAPP script. Cases 0–11 include synthetic calibration,
readback failures, stalled RAPP, quiet failure and restart rejection.
Separate M71 tests cover PLAY shutdown and terminal rejection and a
90,112-byte virtual central transfer with retries. These tests exercise
host models. No target timing, physical RF, or execution of received data
is established.

## PI32v2 r3 -Oz mixed LTO

Bytes include the actual RF object, interpreter and tables. M71 packs
the linked body and relinks its matching prefix including startup and
result space. Gap is the minimum distance to unread input during checked
in-place expansion. RX includes static BSS and DMA.

| RF | Raw | Stream | Prefix | Packed | Over | Gap | RX |
|---|---:|---:|---:|---:|---:|---:|---:|
| Mask | 20916 | 18925 | 532 | 19457 | 3345 | 8269 | 24300 |
| Bit | 21012 | 18987 | 540 | 19527 | 3415 | 8173 | 24396 |
| Both | 22208 | 19297 | 536 | 19833 | 3721 | 6977 | 25592 |
| Scaled | 22284 | 19356 | 536 | 19892 | 3780 | 6901 | 25668 |
| Shared | 22292 | 19383 | 536 | 19919 | 3807 | 6893 | 25676 |
| M61 | 22368 | 19436 | 536 | 19972 | 3860 | 6817 | 25752 |
| Indexed | 21736 | 19738 | 536 | 20274 | 4162 | 7449 | 25120 |

Mask charges 19,597 at entry, 21,428 at EOF and 23,304 during BSS clear
with the 512-byte high reservation. After decoder retirement, raw plus
1,876 BSS occupies 22,792. Holding 1,508 DMA bytes through shutdown
leaves 5,396 of 29,696 private bytes. External staging needs 90,112
separate bytes with unproven ownership. Placement and transport remain
unpriced. Decoder frames sum to 60 bytes for Mask. Peak stack including
LTO body, callbacks and interrupts remains unknown despite separate
1,024 SSP and 4,096 SP reservations.
