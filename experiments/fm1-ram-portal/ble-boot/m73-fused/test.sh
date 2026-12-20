#!/bin/sh
# Run from fm1-ram-portal with the untracked M71 baseline available.
set -eu
mkdir -p scratch
d=$(mktemp -d scratch/m73-test.XXXXXXXX)
case ${1-} in
    --baseline) candidate=ble-boot/m71-play ;;
    '') candidate=ble-boot/m73-fused ;;
    *) exit 2 ;;
esac
# Reuse the independent virtual central, including its assertions.
sed '/^#include "full.c"/d; s/^int main(void)/static void central(void)/' \
    ble-boot/m68-peripheral/link/check.c >"$d/central.h"
build() {
    link=ble-boot/m53-boot/protocol/link.c
    if [ "$1" = ble-boot/m73-fused ]; then link=ble-boot/m73-fused/link.c; fi
    clang -std=c11 -Wall -Wextra -Werror -O2 -I. -I"$d" \
        -fsanitize=undefined,bounds -fno-sanitize-recover=all \
        -DIMPLEMENTATION="\"$1/full.c\"" ble-boot/m73-fused/tests/check.c \
        ble-boot/m68-peripheral/ll/ll.c ble-boot/m68-peripheral/radio/radio.c ble-boot/m61-joint/io/io.c \
        "$link" ble-boot/m53-boot/protocol/probe.c -o "$d/$2"
    "$d/$2" >"$d/$2.trace"
}
build ble-boot/m71-play baseline
build "$candidate" candidate
cmp "$d/baseline.trace" "$d/candidate.trace"
echo "PASS ble-boot/m71-play vs $candidate PLAY and bridge traces ($d)"
