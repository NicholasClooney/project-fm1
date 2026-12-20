# M73 fused PLAY bridge

The fused link saves 95 B packed. It still exceeds the 16,112 B inner
slot by 3,626 B. Even the compressed stream alone is 3,094 B too large.

[Reproduction](../../ble-boot/m73-fused/README.md) uses the same M66 Both calibrated
RF object for two PI32v2 LTO links. M71 comes from 0b4b6e2. M73 replaces
the mailbox entry and compiles the M53 protocol through ble-boot/m73-fused/link.c so
the outer LL can call the shared dispatcher directly. Both retain the
external bridge roots, synthetic PLAY path and shutdown checks. Host
traces compare virtual transfers including 90,112 B and terminal refusal.

| Bytes | M71 | M73 |
|---|---:|---:|
| Raw including low startup | 22208 | 22088 |
| BSS | 1876 | 1880 |
| Compressed body | 19297 | 19206 |
| Prefix including decoder result | 536 | 532 |
| Packed | 19833 | 19738 |
| Over slot | 3721 | 3626 |
| Minimum gap to unread input during expansion | 6977 | 7097 |

The M73 prefix charges 160 B startup, 368 B decoder and 4 B result.
The outer wrapper and placement code are excluded. Expanded startup
and body SHA-256 is
`6c700f1495c25749967a5386eb8929a5e42b41fd7b68c39bf03e49be2ab220e7`.

## Static private RAM

| Phase (bytes of 29,696) | M71 | M73 |
|---|---:|---:|
| Entry with stream | 19969 | 19878 |
| Body verified | 22720 | 22600 |
| BSS clear before decoder return | 24596 | 24480 |
| Boot after decoder retirement | 24084 | 23968 |
| Receive through drain and quarantine | 25592 | 25476 |

The first three rows reserve the entire 512 B high window. DMA needs
1,508 B after decoder retirement, leaving 4,220 B for M73. Staging
uses a separate 90,112 B NOBITS region with unverified ownership.
SSP and SP reserve 1,024 and 4,096 B outside private RAM. Both decoder
frame sums are 60 B. Peak stack including LTO code, callbacks and
interrupts remains unknown. Caller buffers, physical timing, DMA
quiescence and hardware handoff remain unverified.
