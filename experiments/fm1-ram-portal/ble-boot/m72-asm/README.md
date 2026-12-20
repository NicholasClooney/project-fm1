# M72 PI32v2 assembly comparison

Replacing `sha256_transform` saves 55 B in the packed PLAY image.
**Storage still exceeds the 16,112 B inner slot by 3,666 B.** This is
one offline comparison. Keep the FM-1 off. No target code was executed.

## Reproduce

In a fresh worktree missing M71, run this once at the repository root.
Leave the extracted input untracked.

```sh
git archive 0b4b6e2 experiments/fm1-ram-portal/m71 | tar xf -
```

From fm1-ram-portal run `bash ble-boot/m72-asm/run.sh` with the [local RF inputs](../m61-joint/rf/README.md)
and PI32v2 LLVM 23.1.8. Override the default caches with `TOOLCHAIN`
(LLVM bin), `SLEEP3_BASE` and `M48_ARCHIVE` (wl_rf_common.a).
[The driver](study.py) checks the M71 Both mixed LTO image digest,
then relinks with [one assembly leaf](transform.S) and the original
constant table. Generated sources, maps and ELFs stay in scratch.

## Selection and storage

In the final C ELF, `llvm-nm -S --size-sort` ranks text symbols by raw
size. The largest are `boot` (2,886 B), `m61_rf` (2,632), `step` (2,094),
`bridge_step` (1,306), `run` (862) and `sha256_transform` (324).
The sixth is an independent leaf with a fixed block interface and a
host reference. Only this substitution was measured.

| Both LTO | Leaf | Raw | Stream | Prefix | Packed | Over slot | Gap |
|---|---:|---:|---:|---:|---:|---:|---:|
| C | 324 | 22208 | 19297 | 536 | 19833 | 3721 | 6977 |
| Assembly | 286 | 22164 | 19246 | 532 | 19778 | 3666 | 7021 |

Raw includes 160 B of startup. Only the body is compressed. Packed adds
the stream (including its six-byte header) to startup, aligned high code
and four result bytes. The outer wrapper is excluded. The leaf shrank
38 B and `run` moved from 862 to 858 B. The 55 B net saving includes
layout changes, with 51 B from the stream and 4 B from the prefix.
No losing variant was observed in this single trial. Other substitutions
could increase packed size even if their instructions shrink.

## ABI and host evidence

All three linked calls pass `r0 = r1 = ctx`. The input block aliases the
first 64 bytes of the context. Eight 32-bit state words start at offset
76. The leaf saves and restores r4–r15 and uses 256 B for the schedule.
[The host model](check.py) checks the linked prologue and epilogue
separately and interprets the inner disassembly. It checks ordered
64-byte reads, unaligned input, aliasing, schedule and state write
bounds, and the end of the 256 B constant table. Digests match Python
`hashlib` for lengths 0, 1, 3, 55, 56, 63, 64, 65, 119, 120, 255 and 256.

Separate host regressions passed PLAY dispatch, shutdown and terminal
rejection, the 90,112 B virtual transfer with retries and faults, and
2,704,248 RF comparisons including calibration. Both exact streams
expanded successfully. Gap is the minimum distance from an output
write to unread input. Physical transfer and timing remain unverified.

## Static private RAM

| Phase (bytes) | C | Assembly |
|---|---:|---:|
| Entry with stream and high reservation | 19969 | 19918 |
| Body CRC at end of stream | 22720 | 22676 |
| BSS clear and decoder return | 24596 | 24552 |
| Boot after decoder retirement | 24084 | 24040 |
| PLAY receive through shutdown and quarantine | 25592 | 25548 |
| Free during receive out of 29,696 | 4104 | 4148 |

Charge all 512 high bytes until decoder retirement. Receive then needs
raw plus 1,876 B BSS and 1,508 B DMA. External payload staging requires
another 90,112 B with ownership unverified. The leaf frame falls from
336 to 304 B and the decoder frame sum from 60 to 56 B. These occur
in different phases. Total stack use including callbacks and interrupts
remains unknown.
