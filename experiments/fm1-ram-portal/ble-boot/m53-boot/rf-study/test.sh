set -eu
p=ble-boot/m53-boot/rf-study
mkdir -p scratch/m53/rf-study
d=$(mktemp -d scratch/m53/rf-study/run.XXXXXX)
echo "$d"
t=$TOOLCHAIN
"$t/clang" --version
for src in path unpack bus cal service; do
    file=$src
    flags=
    case $src in
        cal) file=bus; flags=-DCAL_ONLY ;;
        service) file=bus; flags=-DSERVICE_ONLY ;;
    esac
    "$t/clang" -target pi32v2 -mcpu=r3 -Oz -fno-jump-tables -ffreestanding -fno-builtin -Wall -Werror -MD -fstack-usage $flags -c "$p/$file.c" -o "$d/$src.o"
done
measure() {
    "$t/ld.lld" -T "$p/measure.ld" --defsym=base="$2" -e "$3" -Map="$d/$1.map" "$d/$4.o" -o "$d/$1.elf"
    "$t/llvm-objdump" -d "$d/$1.elf" > "$d/$1.asm"
    "$t/llvm-objcopy" -O binary "$d/$1.elf" "$d/$1.raw"
    "$t/llvm-readelf" -SW "$d/$1.elf" > "$d/$1.sections"
}
measure direct 0x1c02000 step path
measure resident 0x1c02000 unpack unpack
measure expanded 0x1c03000 step path
for mode in bus cal service; do
    measure "$mode" 0x1c02000 probe "$mode"
    measure "$mode-out" 0x1c03000 probe "$mode"
done
cat "$d"/*.su "$d"/*.d
clang -Wall -Werror -O2 -fsanitize=undefined,bounds -fno-sanitize-recover=all "$p/check.c" -o "$d/check"
python3 -B "$p/measure.py" "$d"
python3 -B -m unittest discover -s "$p" -v
clang -Wall -Werror -O2 -fsanitize=undefined,bounds -fno-sanitize-recover=all "$p/test_bus.c" -o "$d/test_bus"
"$d/test_bus"
