#!/bin/sh
set -eu
mkdir -p scratch
d=$(mktemp -d scratch/m68.XXXXXXXX)
clang -std=c11 -Wall -Wextra -Werror -O2 -I. -fsanitize=undefined,bounds \
    -fno-sanitize-recover=all m68/link/check.c m68/ll/ll.c m68/radio/radio.c \
    m61/io/io.c m53/protocol/link.c m53/protocol/probe.c -o "$d/check"
"$d/check"
