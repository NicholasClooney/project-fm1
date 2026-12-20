#!/bin/sh
set -eu
mkdir -p scratch
out=$(mktemp -d scratch/m68-radio.XXXXXX)
clang -std=c11 -O2 -Wall -Wextra -Werror -fsanitize=undefined,bounds \
  -fno-sanitize-recover=all ble-boot/m61-joint/io/io.c ble-boot/m68-peripheral/radio/radio.c ble-boot/m68-peripheral/radio/test.c -o "$out/check"
"$out/check"
