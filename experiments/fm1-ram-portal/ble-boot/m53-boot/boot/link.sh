#!/bin/sh
set -eu
d=scratch/m53/boot
mkdir -p "$d"
for src in startup.S board.c boot.c nor.c play.c; do
    "$TOOLCHAIN/clang" -target pi32v2 -mcpu=r3 -Oz -nostdinc -ffreestanding -fno-builtin -fstack-usage -Wall -Werror -MMD -c ble-boot/m53-boot/boot/$src -o "$d/${src%.*}.o"
done
"$TOOLCHAIN/ld.lld" -T ble-boot/m53-boot/boot/boot.ld -Map="$d/link.map" -o "$d/a.elf" "$d/startup.o" "$d/board.o" "$d/boot.o" "$d/nor.o" "$d/play.o"
"$TOOLCHAIN/llvm-objcopy" -O binary "$d/a.elf" "$d/raw"
"$TOOLCHAIN/llvm-objdump" -d "$d/a.elf" > "$d/asm"
"$TOOLCHAIN/llvm-readelf" -SWl "$d/a.elf"
wc -c "$d/raw"
