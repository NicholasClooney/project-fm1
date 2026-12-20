#!/bin/sh
set -eu
sh m53/boot/link.sh
d=scratch/m53/boot
clang -DHOST -std=c11 -O2 -Wall -Werror -fsanitize=undefined -fno-sanitize-recover=all m53/boot/*.c -o "$d/check"
for case in return play rec both early config header record child app secondary empty overflow wrap long outside unaligned banks external pending uart bypass once unit fallback capacity busy qe width spi dma cache p33 timer clock base; do
    echo "$case"
    "$d/check" "$case"
done
python3 m53/boot/audit.py
