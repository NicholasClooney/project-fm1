#!/bin/sh
# Host test of the receiver core. Maps the RAM window M83_BASE onto a static buffer by passing its address in.
set -e
cd "$(dirname "$0")"
OUT="${1:-../../../scratch/m83/host}"
mkdir -p "$OUT"
cc -O1 -Wall -Wextra -std=c99 -DM83_PORT=4083u -DM83_BASE="((uintptr_t)ram)" -include stdint.h \
   -o "$OUT/host_test" host_test.c
"$OUT/host_test"
