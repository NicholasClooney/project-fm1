# RF table and code sharing measurements

**Blocked.** All complete links exceed both budgets. These offline models
retain calibration, group 10 RAPP, boot, synthetic PLAY, M57 staging,
shutdown and all three I/O roots. Never load the results or execute
received bytes.

From the experiment directory run `python3 ble-boot/m66-joint/rf/measure.py` with host
clang and [M61 inputs](../../m61-joint/link/README.md). Defaults use local
archives under ~/Source/Projects/project-fm1/scratch. Override SLEEP3
(base), TOOLCHAIN (PI32v2 LLVM 23.1.8-1 bin) and M48 (wl_rf_common.a)
with absolute paths. Keep generated derivatives private in ignored
scratch with the original notices.

- Indexed changes 522 register operands from four bytes to a byte
  indexing 230 distinct words in first-use order. Relocate the replay
  interval after rewriting. This saves 632 raw bytes in LTO but costs
  304 packed bytes as the new stream compresses worse.
- Shared keeps request, get, put, field and pause_us out of line in RF.
- Scaled stores all 43 aligned register addresses divided by four as
  unsigned halfwords. Replay multiplies by four. Both combines scaled
  addresses and shared calls. Each variant starts from M61.

## Complete links in bytes

Mixed LTO keeps the precompiled RF object. All links have 1,656 B BSS.
Packed includes the six-byte stream header, startup with identity and
padding (160), wrapper (44), decoder (216) and result space (4).
The slot is 16,112 B after the outer wrapper.

| Variant | Raw | Stream | Packed | Over slot | Private minimum | Shortfall | Frame sum |
|---|---:|---:|---:|---:|---:|---:|---:|
| M61 mock | 20572 | 17631 | 18055 | 1943 | 40123 | 10427 | 2096 |
| M61 LTO | 20288 | 17417 | 17841 | 1729 | 39625 | 9929 | unknown |
| Indexed mock | 19940 | 17937 | 18361 | 2249 | 39797 | 10101 | 2092 |
| Indexed LTO | 19656 | 17721 | 18145 | 2033 | 39297 | 9601 | unknown |
| Shared mock | 20496 | 17581 | 18005 | 1893 | 39997 | 10301 | 2100 |
| Shared LTO | 20212 | 17364 | 17788 | 1676 | 39496 | 9800 | unknown |
| Scaled mock | 20488 | 17551 | 17975 | 1863 | 39959 | 10263 | 2096 |
| Scaled LTO | 20204 | 17334 | 17758 | 1646 | 39458 | 9762 | unknown |
| Both mock | 20412 | 17503 | 17927 | 1815 | 39835 | 10139 | 2100 |
| Both LTO | 20128 | 17284 | **17708** | 1596 | 39332 | 9636 | unknown |

Private minimum = packed + raw − 160 + BSS for disjoint expansion in
29,696 B. The 90,112 B staging buffer remains reserved. In-place output
would overwrite the decoder and stream. Peak RAM remains unknown.
Static frame sums (prefix separately 44 B) exclude interrupts and
external callback bounds. Safe relocation and cache behavior are unproven.

## Host checks

Each variant matched all 2,704,248 ordered requests across twelve M61
cases byte for byte under UBSan/bounds, including the RAPP stall.
The reference shares the SDK data and synthetic plant. Physical V15
ordering, real BLE operation, IRQ ownership and safe shutdown are open.

The M61 harness checks linked sections, retained symbols, call edges,
undefined references and disassembly. Each linked body passed host
decoder byte equality, every truncation, wrong output size, header,
CRC and literal mutations and invalid initial distance. These checks
cover the outer stream. RF operands are private constants. Regression
runs include M59, M61 PLAY terminal rejection, SPI/poll/DMA, shutdown
and M57 staging with APP1 round trips.
