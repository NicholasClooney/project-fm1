# Cross-RF LTO

**BLOCK.** Keeping the RF entry out of line saves 114 B against
[M61 full-lto](../../m61-joint/link/README.md). Both constraints still fail
before a real BLE link layer or radio backend. Offline sizing only.

From the experiment root run `python3 ble-boot/m66-joint/lto/measure.py` with Python
3.9+, host clang and PI32v2 LLVM 23.1.8-1 (r3, -Oz). Defaults use the
local M37/M48 and Sleep3 scratch caches. Else set TOOLCHAIN to the LLVM
bin directory, SLEEP3_BASE to tp/base and M48_ARCHIVE to wl_rf_common.a
as in [M61 RF](../../m61-joint/rf/README.md). Keep scratch derivatives private
with upstream notices. Only native tests run. Never load the target ELFs.

## Joint bytes

| RF input | Raw | Stream | Packed | Over 16112 | BSS | Private live | Over 29696 |
|---|---:|---:|---:|---:|---:|---:|---:|
| M61 native object |20288|17417|17841|1729|1656|39625|9929|
| LTO default |20428|17558|17982|1870|1656|39906|10210|
| LTO noinline m61_rf |20148|17303|17727|1615|1656|39371|9675|

The outer 16 B wrapper is already deducted. Raw includes linker gaps.
One M53 stream covers raw after byte offset 160, including body padding,
and costs six header bytes within the stream. Add 160 startup bytes
(entry, padding, identity and normal), 44 wrapper, 216 decoder and 4
result bytes. Private live models disjoint peak demand as packed + raw
− 160 + BSS. The separate 90112 B NOLOAD payload stays reserved. No
stack or payload reuse. Prefix frame sum is 44 B. LTO stack high water,
IRQ frames, callbacks and external fixtures are unknown. The prefix
link models cost only. Expansion at 01C020A0 would overwrite the decoder
and input. No safe relocation, transfer or cache synchronization shown.

## Checks

Run M61 unchanged first. Recompile its generated radio.c as bitcode,
changing only the entry declaration for the noinline trial. A scratch
copy of joint.py runs just the full LTO case with startup and one merged
object in the map. Default LTO folds m61_rf into boot. Check normal
reachability through boot to calibration, RAPP patch, window, mode,
receiver and SHA helpers in both trials, plus m61_rf in the second.
Keep synthetic PLAY, shutdown, staging, protocol and all three I/O roots.
Compare program, fields, address, RAPP, VGA and AGC bytes in each ELF
against the baseline. Host decoding matched every body byte and rejected
every truncation, wrong output length, damaged header, CRC, literal and
invalid initial distance.

M61's twelve host cases matched 2704248 ordered requests against the
reference script, including the group 10 stall. PLAY, shutdown, SPI,
poll and DMA tests passed. Additional regressions passed with TOOLCHAIN
exported using `sh ble-boot/m53-boot/boot/test.sh`, `sh ble-boot/m53-boot/protocol/test.sh` and
`sh ble-boot/m53-boot/staging/test.sh`. Host traces check the shared RF source only.
Target execution, group 10 hardware identity, actual mailbox transport,
timing and full power-off remain unverified.
