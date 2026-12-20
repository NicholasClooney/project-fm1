#!/bin/sh
# Local caches only. M66's two drivers use different environment names.
set -eu
cache="$HOME/Source/Projects/project-fm1/scratch"
member=experiments/fm1-ram-portal/scratch
export TOOLCHAIN=${TOOLCHAIN:-$cache/m37-design/$member/m37-sizing-tools/llvm/bin}
export SLEEP3_BASE=${SLEEP3_BASE:-$cache/tidepool-zip/tp/base}
export M48_ARCHIVE=${M48_ARCHIVE:-$cache/m48-worker/$member/wl_rf_common.a}
export SLEEP3="$SLEEP3_BASE" M48="$M48_ARCHIVE"
sh m71/test.sh
log=$(mktemp scratch/m74-rf.XXXXXXXX)
echo "M66 log in $log"
python3 -B m66/rf/measure.py >"$log"
rf=$(sed -n 's|^M61 packed 9425 \(scratch/[^ ]*\)/m61_rf.o$|\1|p' "$log")
test -f "$rf/both.o"
python3 -B m74/measure.py "$TOOLCHAIN" "$SLEEP3_BASE/bsp/chip" "$rf"
