#!/bin/sh
set -eu
p=ble-boot/m53-boot/protocol
d=scratch/m53/protocol
mkdir -p "$d"
for src in probe link runtime; do
    "$TOOLCHAIN/clang" -target pi32v2 -mcpu=r3 -Oz -ffreestanding -fno-builtin \
        -ffunction-sections -fdata-sections -fstack-usage -Wall -Werror -MD \
        -c "$p/$src.c" -o "$d/$src.o"
done
"$TOOLCHAIN/ld.lld" --gc-sections -T "$p/probe.ld" -Map="$d/link.map" \
    -o "$d/probe.elf" "$d/probe.o" "$d/link.o" "$d/runtime.o"
"$TOOLCHAIN/llvm-objdump" -d "$d/probe.elf" > "$d/asm"
"$TOOLCHAIN/llvm-objcopy" -O binary "$d/probe.elf" "$d/raw"
"$TOOLCHAIN/llvm-readelf" -SW "$d/probe.elf"
python3 ble-boot/m53-boot/protocol/audit.py
