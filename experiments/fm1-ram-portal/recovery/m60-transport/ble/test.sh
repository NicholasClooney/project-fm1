#!/bin/sh
set -eu
mkdir -p scratch/m60
w=$(mktemp -d scratch/m60/ble.XXXXXX)
mkdir "$w/protocol" "$w/staging"
cp ble-boot/m53-boot/protocol/*.[ch] "$w/protocol/"
cp ble-boot/m53-boot/staging/measure.ld ble-boot/m53-boot/staging/stage.c ble-boot/m53-boot/staging/sha256.inc "$w/staging/"
patch -F0 "$w/protocol/link.c" < recovery/m60-transport/ble/window.patch
# Reuse M57's host harness, replacing the sender and its scenarios.
sed '/^static void load(/,/^}/d; /^static void test(/,/^}/c\
#include "batch.inc"
' ble-boot/m53-boot/staging/check.c > "$w/staging/check.c"
cp recovery/m60-transport/ble/batch.inc "$w/staging/"
# Keep the original linker, packer, decoder and frame audit.
sed 's/6ae41507e34b5fec54881955bb210326da42ed11a32bb4c4dad5f8033c15a704/fd7f8a62a2f2e462e073c84d9546d55906a70d01aebf2ab99ff3081a542e891e/' ble-boot/m53-boot/staging/measure.py > "$w/staging/measure.py"
sed "s|^p=ble-boot/m53-boot/staging|p=$w/staging|; s|^q=ble-boot/m53-boot/protocol|q=$w/protocol|; s|scratch/m57|scratch/m60|g; s|clang -O2|clang -Im53/staging -O2|" ble-boot/m53-boot/staging/test.sh > "$w/build.sh"
sh "$w/build.sh"
