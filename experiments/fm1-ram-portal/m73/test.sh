#!/bin/sh
# Run from fm1-ram-portal with the untracked M71 baseline available.
set -eu
mkdir -p scratch
d=$(mktemp -d scratch/m73-test.XXXXXXXX)
case ${1-} in
    --baseline) candidate=m71 ;;
    '') candidate=m73 ;;
    *) exit 2 ;;
esac
# Reuse the independent virtual central, including its assertions.
sed '/^#include "full.c"/d; s/^int main(void)/static void central(void)/' \
    m68/link/check.c >"$d/central.h"
build() {
    link=m53/protocol/link.c
    if [ "$1" = m73 ]; then link=m73/link.c; fi
    clang -std=c11 -Wall -Wextra -Werror -O2 -I. -I"$d" \
        -fsanitize=undefined,bounds -fno-sanitize-recover=all \
        -DIMPLEMENTATION="\"$1/full.c\"" m73/tests/check.c \
        m68/ll/ll.c m68/radio/radio.c m61/io/io.c \
        "$link" m53/protocol/probe.c -o "$d/$2"
    "$d/$2" >"$d/$2.trace"
}
build m71 baseline
build "$candidate" candidate
cmp "$d/baseline.trace" "$d/candidate.trace"
echo "PASS m71 vs $candidate PLAY and bridge traces ($d)"
