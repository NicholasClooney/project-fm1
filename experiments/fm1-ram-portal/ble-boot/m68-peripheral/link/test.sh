#!/bin/sh
set -eu
mkdir -p scratch
d=$(mktemp -d scratch/m68.XXXXXXXX)
clang -std=c11 -Wall -Wextra -Werror -O2 -I. -fsanitize=undefined,bounds \
    -fno-sanitize-recover=all ble-boot/m68-peripheral/link/check.c ble-boot/m68-peripheral/ll/ll.c ble-boot/m68-peripheral/radio/radio.c \
    ble-boot/m61-joint/io/io.c ble-boot/m53-boot/protocol/link.c ble-boot/m53-boot/protocol/probe.c -o "$d/check"
"$d/check"
