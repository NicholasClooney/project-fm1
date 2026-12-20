#!/bin/sh
set -eu
mkdir -p scratch
d=$(mktemp -d scratch/m71-test.XXXXXXXX)
python3 -B -m unittest discover -s ble-boot/m67-expand
sh ble-boot/m68-peripheral/link/test.sh
sh ble-boot/m68-peripheral/radio/test.sh
clang -std=c11 -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all \
    ble-boot/m68-peripheral/ll/ll.c ble-boot/m68-peripheral/ll/check.c -o "$d/ll"
"$d/ll"
dispatch_test() {
    sed "s|#include \"full.c\"|#include \"ble-boot/m71-play/$2\"|" "$1" >"$d/check.c"
    clang -std=c11 -Wall -Wextra -Werror -O2 -I. -fsanitize=undefined,bounds \
        -fno-sanitize-recover=all "$d/check.c" ble-boot/m68-peripheral/ll/ll.c ble-boot/m68-peripheral/radio/radio.c \
        ble-boot/m61-joint/io/io.c ble-boot/m53-boot/protocol/link.c ble-boot/m53-boot/protocol/probe.c -o "$d/check"
    "$d/check"
}
dispatch_test ble-boot/m61-joint/link/check.c full.c
dispatch_test ble-boot/m68-peripheral/link/check.c dispatch.h
sh ble-boot/m53-boot/protocol/test.sh
