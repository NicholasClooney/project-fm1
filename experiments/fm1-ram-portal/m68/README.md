# M68 offline BLE peripheral

A virtual central can discover the M53 service and deliver 90,112 bytes
through the single-link model to the M57 validation spy. The smallest
joint link exceeds the 16,112 B slot by **3,577 B** packed. Physical
packet transfer stays blocked. Keep the FM-1 off and never load the ELFs.

- [LL](ll/README.md) models advertising, connection events, ACKs and retransmission.
- [Radio](radio/README.md) traces register requests against M61 mock I/O.
- [Joint link](link/README.md) reproduces the central regression and PI32v2 accounting.

## Joint measurements

Bytes on PI32v2 r3 at -Oz. Deltas compare each row with the corresponding
[M61 full link](../m61/link/README.md) rebuilt with the same RF object.

| Link | Raw | Packed | BSS | Raw + BSS | Packed excess | Private deficit |
|---|---:|---:|---:|---:|---:|---:|
| M61 mock | 20572 | 18055 | 1656 | 22228 | 1943 | 10427 |
| M68 mock | 22624 | 20055 | 1836 | 24460 | 3943 | 14659 |
| Increase | 2052 | 2000 | 180 | 2232 | 2000 | 4232 |
| M61 mixed LTO | 20288 | 17841 | 1656 | 21944 | 1729 | 9929 |
| M68 mixed LTO | 22184 | 19689 | 1836 | 24020 | 3577 | 13853 |
| Increase | 1896 | 1848 | 180 | 2076 | 1848 | 3924 |

The packed sizes include 424 B of startup, decoder and padding plus
19,631 or 19,265 B of compressed body. Keeping the LTO source live while
expanding needs 19,689 + 22,184 − 160 + 1,836 = 43,549 B in a 29,696 B
private region. Staging stays separate. The non-LTO static frame sum
rises from 2,096 to 2,428 B. Peak stack, external callbacks and LTO frames
remain unknown. No safe expansion layout or real-time service bound follows.
