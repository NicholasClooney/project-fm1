#!/bin/sh
set -eu
p=ble-boot/m53-boot/staging
q=ble-boot/m53-boot/protocol
t=$TOOLCHAIN
mkdir -p scratch/m57
d=$(mktemp -d scratch/m57/run.XXXXXX)
echo "$d"
"$t/clang" --version
for src in probe link runtime stage; do
    case $src in
        stage) path=$p ;;
        *) path=$q ;;
    esac
    "$t/clang" -target pi32v2 -mcpu=r3 -Oz -ffreestanding -fno-builtin \
        -ffunction-sections -fdata-sections -fstack-usage -Wall -Werror -MD \
        -c "$path/$src.c" -o "$d/$src.o"
done
measure() {
    name=$1
    base=$2
    entry=$3
    shift 3
    "$t/ld.lld" --gc-sections -T "$p/measure.ld" --defsym=base="$base" -e "$entry" \
        -Map="$d/$name.map" "$@" -o "$d/$name.elf"
    "$t/llvm-objdump" -d "$d/$name.elf" > "$d/$name.asm"
    "$t/llvm-objcopy" -O binary "$d/$name.elf" "$d/$name.raw"
}
"$t/clang" -target pi32v2 -mcpu=r3 -Oz -fno-jump-tables -ffreestanding -fno-builtin -Wall -Werror -MD -fstack-usage -c ble-boot/m53-boot/rf-study/unpack.c -o "$d/unpack.o"
measure decoder 0x1c02000 unpack "$d/unpack.o"
set -- "$d/probe.o" "$d/link.o" "$d/runtime.o"
for addr in 2000 4000; do
    measure base$addr 0x1c0$addr step "$@"
    measure full$addr 0x1c0$addr run "$@" "$d/stage.o"
done
cat "$d"/*.su
clang -O2 -Wall -Wextra -Werror -fsanitize=undefined,bounds -fno-sanitize-recover=all \
    "$p/check.c" "$q/link.c" "$q/probe.c" -o "$d/check"
python3 -B "$p/measure.py" "$d"
