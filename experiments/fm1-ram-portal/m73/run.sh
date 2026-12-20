#!/bin/sh
# Local M66 caches only.
set -eu
cache="$HOME/Source/Projects/project-fm1/scratch"
member=experiments/fm1-ram-portal/scratch
export TOOLCHAIN=${TOOLCHAIN:-$cache/m37-design/$member/m37-sizing-tools/llvm/bin}
export SLEEP3_BASE=${SLEEP3_BASE:-$cache/tidepool-zip/tp/base}
export M48_ARCHIVE=${M48_ARCHIVE:-$cache/m48-worker/$member/wl_rf_common.a}
export SLEEP3="$SLEEP3_BASE" M48="$M48_ARCHIVE"
sh m71/test.sh
sh m73/test.sh
d=$(mktemp -d scratch/m73-inputs.XXXXXXXX)
echo "Baseline logs in $d"
python3 -B m66/rf/measure.py >"$d/rf"
joint=$(grep '^scratch/m61\.' "$d/rf")
python3 -B m67/target.py "$TOOLCHAIN" "$joint"
rf=$(sed -n 's|^M61 packed 9425 \(scratch/[^ ]*\)/m61_rf.o$|\1|p' "$d/rf")
python3 -B m73/measure.py "$TOOLCHAIN" "$rf/both.o"
