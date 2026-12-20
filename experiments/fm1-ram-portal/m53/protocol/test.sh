#!/bin/sh
set -eu
out=scratch/m53/protocol
mkdir -p "$out"
for mode in optimized checked; do
    if [ "$mode" = checked ]; then
        set -- -O1 -fsanitize=undefined,bounds -fno-sanitize-recover=all
    else
        set -- -O2
    fi
    clang -std=c11 -pedantic -Wall -Wextra -Werror "$@" \
        m53/protocol/link.c m53/protocol/central.c -o "$out/$mode"
    "$out/$mode"
done
