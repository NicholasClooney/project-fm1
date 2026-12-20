# M68 offline BLE peripheral

A virtual central can discover the M53 service and deliver 90,112 bytes
through the single-link model to the M57 validation spy. The smallest
joint link exceeds the 16,112 B slot by **3,655 B** packed. Physical
packet transfer stays blocked. Keep the FM-1 off and never load the ELFs.

- [LL](ll/README.md) models advertising, connection events, ACKs and retransmission.
- [Radio](radio/README.md) traces register requests against M61 mock I/O.
- [Joint link](link/README.md) reproduces the central regression and PI32v2 accounting.

## Joint measurements

Bytes on PI32v2 r3 at -Oz. Deltas compare each row with the corresponding
[M61 full link](../m61-joint/link/README.md) rebuilt with the same RF object.

| Link | Raw | Packed | BSS | Raw + BSS | Packed excess | Private deficit |
|---|---:|---:|---:|---:|---:|---:|
| M61 mock | 20572 | 18055 | 1656 | 22228 | 1943 | 10427 |
| M68 mock | 22680 | 20113 | 1836 | 24516 | 4001 | 14773 |
| Increase | 2108 | 2058 | 180 | 2288 | 2058 | 4346 |
| M61 mixed LTO | 20288 | 17841 | 1656 | 21944 | 1729 | 9929 |
| M68 mixed LTO | 22260 | 19767 | 1836 | 24096 | 3655 | 14007 |
| Increase | 1972 | 1926 | 180 | 2152 | 1926 | 4078 |

The packed sizes include 424 B of startup, decoder and padding plus
19,689 or 19,343 B of compressed body. Keeping the LTO source live while
expanding needs 19,767 + 22,260 − 160 + 1,836 = 43,703 B in a 29,696 B
private region. Staging stays separate. The non-LTO static frame sum
rises from 2,096 to 2,440 B. Peak stack, external callbacks and LTO frames
remain unknown. No safe expansion layout or real-time service bound follows.
