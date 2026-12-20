#!/bin/sh
set -eu
out=scratch/m53/protocol
mkdir -p "$out"
for mode in optimized checked ${ASAN:+address}; do
    case $mode in
        checked) set -- -O1 -fsanitize=undefined,bounds -fno-sanitize-recover=all ;;
        address) set -- -O1 -fsanitize=address ;;
        optimized) set -- -O2 ;;
    esac
    build() {
        clang -std=c11 -pedantic -Wall -Wextra -Werror "$@"
    }
    build "$@" ble-boot/m53-boot/protocol/link.c ble-boot/m53-boot/protocol/central.c -o "$out/$mode"
    # Leave the central's libc oracle and sanitizer interceptors intact.
    for src in runtime link; do
        build "$@" -ffreestanding -fno-builtin -Dmemcpy=p_copy -Dmemcmp=p_compare \
            -Dmemset=p_fill -c ble-boot/m53-boot/protocol/$src.c -o "$out/$src.host.o"
    done
    build "$@" "$out/link.host.o" "$out/runtime.host.o" ble-boot/m53-boot/protocol/central.c -o "$out/local"
    build "$@" "$out/link.host.o" "$out/runtime.host.o" ble-boot/m53-boot/protocol/events.c -o "$out/events"
    for exe in "$mode" local events; do
        python3 -c 'import subprocess, sys
subprocess.run([sys.argv[1]], check=True, timeout=45)' "$out/$exe" > "$out/$exe.log"
    done
    diff -u "$out/$mode.log" "$out/local.log"
    echo "$mode parity"
    cat "$out/$mode.log"
done
