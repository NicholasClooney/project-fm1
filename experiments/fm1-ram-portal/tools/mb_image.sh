#!/usr/bin/env bash
# Build the modded MB (m-bootloader) image and copy it to scratch/m79/mb/.
# Prints SHA-256 and size of each product. Builds only; nothing is flashed.
#
#   tools/mb_image.sh [MB_SRC]
#
# MB_SRC defaults to wifi/m-apps/m-bootloader (the unmodified bundled copy).
# TODO(part 2): set MB_SRC_DEFAULT to the modded MB tree once it lands, and pin
# the product names below. Needs the pi32v2 toolchain, Rust and upkr as in the
# m-bootloader README: export TOOLCHAIN, PI32V2_RUST and UPKR if not in its folder.
set -euo pipefail
MB_SRC_DEFAULT="wifi/m-apps/m-bootloader"
MB_SRC="${1:-$MB_SRC_DEFAULT}"
OUT="scratch/m79/mb"
# FM-1 products: RAM stage for run-ram, boot image, and the M-UPGRADE package.
PRODUCTS=(build/fm1/stage-ram.bin build/fm1/uboot.boot build/fm1/uboot.fwsc)

[ -f "$MB_SRC/Makefile" ] || { echo "no Makefile in $MB_SRC" >&2; exit 2; }
mkdir -p "$OUT"
make -C "$MB_SRC" all
for p in "${PRODUCTS[@]}"; do
  src="$MB_SRC/$p"
  [ -f "$src" ] || { echo "missing product $src" >&2; exit 3; }
  cp "$src" "$OUT/"
  f="$OUT/$(basename "$p")"
  printf '%s  %s bytes  sha256 %s\n' "$f" "$(wc -c < "$f" | tr -d ' ')" "$(shasum -a 256 "$f" | cut -d' ' -f1)"
done
