# M66 joint image size

**All 12 complete links exceed both budgets.** Both LTO saves 133 B
against the reproduced [M61 full-lto](../m61-joint/link/README.md) baseline
of 17,841 B. It still needs **1,596 B** more storage and at least
**9,636 B** more private RAM. Indexed LTO minimizes RAM demand but saves
only another 35 B there and costs 437 B more storage than Both LTO.
Keep the FM-1 off. Never load these outputs or execute received bytes.

## Complete links by packed size

Bytes, counting the shared M61 baseline once. All retain calibration,
group 10 RAPP, M53 boot, synthetic PLAY, M57 staging, shutdown and SPI,
poll and DMA roots. Compact and standalone probes are excluded.

| Link | Raw | Stream | Packed | Over slot | Private minimum | RAM shortfall |
|---|---:|---:|---:|---:|---:|---:|
| Both LTO | 20,128 | 17,284 | 17,708 | 1,596 | 39,332 | 9,636 |
| Cross-RF noinline | 20,148 | 17,303 | 17,727 | 1,615 | 39,371 | 9,675 |
| Scaled LTO | 20,204 | 17,334 | 17,758 | 1,646 | 39,458 | 9,762 |
| Shared LTO | 20,212 | 17,364 | 17,788 | 1,676 | 39,496 | 9,800 |
| M61 LTO | 20,288 | 17,417 | 17,841 | 1,729 | 39,625 | 9,929 |
| Both mock | 20,412 | 17,503 | 17,927 | 1,815 | 39,835 | 10,139 |
| Scaled mock | 20,488 | 17,551 | 17,975 | 1,863 | 39,959 | 10,263 |
| Cross-RF default | 20,428 | 17,558 | 17,982 | 1,870 | 39,906 | 10,210 |
| Shared mock | 20,496 | 17,581 | 18,005 | 1,893 | 39,997 | 10,301 |
| M61 mock | 20,572 | 17,631 | 18,055 | 1,943 | 40,123 | 10,427 |
| Indexed LTO | 19,656 | 17,721 | 18,145 | 2,033 | 39,297 | 9,601 |
| Indexed mock | 19,940 | 17,937 | 18,361 | 2,249 | 39,797 | 10,101 |

[RF variants](rf/README.md) keep a native RF object even in mixed LTO.
Scaled encodes aligned addresses in halfwords. Shared keeps five RF
helpers out of line. Both combines those changes. Indexed replaces
register operands with dictionary indices. Its LTO raw size drops by
632 B from M61 LTO but the compressed stream grows by 304 B.
[Cross-RF LTO](lto/README.md) instead uses M61 RF bitcode with default
inlining or an out-of-line RF entry. No combined savings are assumed.

## Budget limits

The 16,112 B slot already excludes the 16 B outer wrapper. Packed size
includes the stream with its 6 B header plus 160 B startup, identity
and padding, 44 B wrapper, 216 B decoder and 4 B result space.
Disjoint expansion needs at least packed + raw − 160 + 1,656 B BSS in
29,696 B. The 90,112 B staging buffer stays reserved. In-place output
would overwrite live input and decoder code. Safe relocation and cache
synchronization remain open. Actual peak RAM is unknown. Mock frame sums
of 2,092–2,100 B and the separate 44 B prefix frame sum do not bound
LTO stack, interrupts, external callbacks or fixtures.

## Reproduce and verify

From the experiment root with Python 3.9+, host clang and PI32v2 LLVM
23.1.8-1, run each study independently. Both rerun M61. For paths outside
the local scratch caches, export TOOLCHAIN (LLVM bin) and set SLEEP3 and
SLEEP3_BASE to the same Sleep3 base, M48 and M48_ARCHIVE to the same
M48 wl_rf_common.a. Keep derivatives private with upstream notices.

```sh
python3 ble-boot/m66-joint/rf/measure.py
python3 ble-boot/m66-joint/lto/measure.py
```

The link audits check retained code and data. Host decoding matched
every body byte and rejected all truncations, wrong lengths, damaged
headers, CRC and literal mutations and invalid initial distances.
Each RF variant matched 2,704,248 ordered requests across twelve host
cases including the RAPP stall. Cross-RF uses the shared source trace
and checks tables and reachability in each ELF. Regressions cover PLAY
terminal rejection, shutdown, SPI, polling, DMA and staging. See the
study reports for boot, protocol and APP1 coverage.

The reference shares SDK data and a synthetic plant. V15 ordering,
a real BLE link layer, physical I/O, IRQ ownership, DMA visibility,
timing and safe power-off remain unverified.
