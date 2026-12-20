#!/bin/bash
set -euo pipefail
cache="$HOME/Source/Projects/project-fm1/scratch"
member=experiments/fm1-ram-portal/scratch
export TOOLCHAIN=${TOOLCHAIN:-$cache/m37-design/$member/m37-sizing-tools/llvm/bin}
export SLEEP3=${SLEEP3_BASE:-$cache/tidepool-zip/tp/base}
export M48=${M48_ARCHIVE:-$cache/m48-worker/$member/wl_rf_common.a}
sh ble-boot/m71-play/test.sh
d=$(mktemp -d scratch/m72.XXXXXXXX)
echo "RF controls in $d"
python3 -B ble-boot/m66-joint/rf/measure.py >"$d/rf"
grep '^both matched 2704248' "$d/rf"
rf=$(sed -n 's|^M61 packed 9425 \(scratch/[^ ]*\)/m61_rf.o$|\1|p' "$d/rf")
python3 -B ble-boot/m72-asm/study.py "$TOOLCHAIN" "$rf"
