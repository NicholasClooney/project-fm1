#!/bin/sh
set -eu
mkdir -p scratch
d=$(mktemp -d scratch/m71-test.XXXXXXXX)
python3 -B -m unittest discover -s m67
sh m68/link/test.sh
sh m68/radio/test.sh
clang -std=c11 -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all \
    m68/ll/ll.c m68/ll/check.c -o "$d/ll"
"$d/ll"
dispatch_test() {
    sed "s|#include \"full.c\"|#include \"m71/$2\"|" "$1" >"$d/check.c"
    clang -std=c11 -Wall -Wextra -Werror -O2 -I. -fsanitize=undefined,bounds \
        -fno-sanitize-recover=all "$d/check.c" m68/ll/ll.c m68/radio/radio.c \
        m61/io/io.c m53/protocol/link.c m53/protocol/probe.c -o "$d/check"
    "$d/check"
}
dispatch_test m61/link/check.c full.c
dispatch_test m68/link/check.c dispatch.h
sh m53/protocol/test.sh
