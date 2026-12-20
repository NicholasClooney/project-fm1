# Boot compression on B

The smallest linked variant with the stock decoder costs **23,960 B**, 7,848 B over the 16,112 B payload limit. Its RAM footprint still exceeds the private region by 15,616 B. These are PI32v2 link measurements and host round trips only. No joined image or board test.

## Same receiver and boot paths

Use [boot-budget B](boot-budget.md) with PLAY frame counting, REC rescue and normal checked XIP. No APP1 transfer. Keep stage 0 unchanged at 2,516 B including checked unpack, inverse filter and CRC. Only 164 B are separately named Upkr bit/number helpers, with more code inlined. Packs include the 8 B header. Totals exclude the outer 16 B wrapper.

| Radio / encoder | Stage 1 raw | Pack | Total | Flash excess | Pack scratch excess | RAM excess incl. BSS |
|---|---:|---:|---:|---:|---:|---:|
| -Oz greedy | 32036 | 22991 | 25507 | 9395 | 6819 | 15648 |
| -Oz official -9 | 32036 | 21451 | 23967 | 7855 | 5279 | 15648 |
| -Os official -9 | 32592 | 22059 | 24575 | 8463 | 5887 | 16200 |
| -Oz safe folding and linker -O2, official -9 | 32004 | 21444 | 23960 | 7848 | 5272 | 15616 |

Changing LTO to O2 or the minsize inline hint threshold to zero separately gave byte-identical -Oz output. Safe folding saves 32 raw bytes and 7 packed. Same Rust boot object throughout. Map checks cover boot_main, rx_loop, frame counters, br, BLE start/poll, RF execution, RX/event interrupts, LL and ATT. Inlined PLAY and mount/XIP/CRC paths are checked in the common source. Symbol retention alone cannot verify behavior.

Stage 1 has 26,924 B from 0x01C029D4 to 0x01C09300. Even folded, initialized bytes end at 0x01C0A6D8 (+5,080), crossing stage 0 data (256 reserved, 80 used), exception stack (1,024) and main stack (4,096 reserved, depth unknown). BSS ends at 0x01C0D000, overlapping 10,240 B of unpack scratch starting at 0x01C0A800. Scratch holds up to 16,172 packed bytes then 641 probability bytes at 0x01C0E72C. BSS reuse after unpack would leave the stack collision and both stock size checks failing.

## Host-only codecs

On the same call-filtered -Oz bytes, raw DEFLATE 9 gave 23,397 B, bzip2 9 gave 24,977 B and raw LZMA1 9 extreme (32 KiB dictionary, lc/lp/pb 2/1/1) gave 21,393 B. Each decoded and reversed the filter exactly. Even granting zero stage 0, header and decoder cost, the smallest stream exceeds the slot by 5,281 B. No alternative target decoder, workspace or stack measured. The dictionary setting need not imply separate RAM if output doubles as history.

## Reproduce

From the experiment, prepare scratch/B (MBL tree), B.ld, B.o, B.bin, B.map, greedy B.pack and Os.bin/Os.map under scratch as in boot-budget. Use the same LLVM bin and the upstream CI encoder. For the two controls replace O3 with O2 or 50 with 0 in the base link, omit both folding flags and compare .text with B.bin using cmp.

```sh
cargo install --locked --git https://github.com/exoticorn/upkr --rev a9e56d9d50d1f64cab7590f2c584a12b173e7715 --root scratch/official upkr
export UPKR="$PWD/scratch/official/bin/upkr"
d=scratch/B/build/fm1
"$TOOLCHAIN/bin/ld.lld" -mllvm -inline-minsize-hint-threshold=50 --plugin-opt=O3 \
  --icf=safe -O2 --relax --gc-sections --just-symbols="$d/stage0.syms" \
  -T scratch/B.ld -Map scratch/fold.map -o scratch/fold.elf \
  "$d/s1/mboot.o" scratch/B/build/rust/core.o scratch/B.o
"$TOOLCHAIN/bin/llvm-objcopy" -O binary -j .text scratch/fold.elf scratch/fold.bin
for f in B Os fold; do
  out=$f
  if [ "$f" = B ]; then out=nine; fi
  python3 scratch/B/tools/pack_stage1.py scratch/$f.bin scratch/$out.pack
done
python3.13 recovery/boot-compression.py
```

The script checks the -Oz digest, maps and stock host upkr-test (byte equality, damage and truncation). Its 32 KiB output buffer is larger than actual boot room.
