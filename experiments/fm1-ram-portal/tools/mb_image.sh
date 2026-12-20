#!/usr/bin/env bash
# Build the modded MB (m-bootloader v3.1 + WIFI menu item) pinned to the flasher write app.
# Order matters: the MB trusts a compiled-in length and SHA-256 of the exact slot app, so
# build flasher-write.app, pin it, then build the MB. Any flasher change means a new MB build.
# Builds only; nothing is flashed. Run from the experiment root.
#
#   tools/mb_image.sh [APP]      APP defaults to scratch/m79-flasher/flasher-write.app
#
# Needs TOOLCHAIN, PI32V2_RUST, UPKR (see wifi/m79-mb-wifi-menu/README.md). Output:
# scratch/m79/mb/uboot.boot, with size and SHA-256 printed for the app, the pin and the MB.
set -euo pipefail
APP="${1:-scratch/m79-flasher/flasher-write.app}"
OUT="scratch/m79/mb"
if [ ! -f "$APP" ]; then
  echo "missing $APP: build it first with: python3 -B wifi/m79-flasher/build.py --write" >&2; exit 2
fi
python3 tools/slot_image.py "$APP" --check   # APP1 trailer, CRC and the 128 KiB fit; the slot image is a separate step
mkdir -p "$OUT"
APP_ABS="$(cd "$(dirname "$APP")" && pwd)/$(basename "$APP")"   # build.sh runs from another directory
sh wifi/m79-mb-wifi-menu/build.sh pin "$APP_ABS"
BOOT="scratch/m79-mb-wifi/mb/build/fm1/uboot.boot"
[ -f "$BOOT" ] || { echo "missing $BOOT" >&2; exit 3; }
cp "$BOOT" "$OUT/uboot.boot"
size() { wc -c < "$1" | tr -d ' '; }
sha() { shasum -a 256 "$1" | cut -d' ' -f1; }
printf 'pinned app  %s bytes  sha256 %s\n' "$(size "$APP")" "$(sha "$APP")"
printf 'MB boot     %s: %s bytes  sha256 %s\n' "$OUT/uboot.boot" "$(size "$OUT/uboot.boot")" "$(sha "$OUT/uboot.boot")"
