#!/bin/sh
# M79: the FM-1 bootloader with the WIFI item = upstream m-bootloader at f71b87f (v3.1) + wifi-menu.patch + overlay/.
# Nothing is flashed or run on a device; the output goes to the gitignored $WORK (default scratch/m79-mb-wifi).
#
#   sh build.sh test            host tests (Linux; on macOS: sh build.sh test-mac)
#   sh build.sh size            build the FM-1 boot and print its packed size against the 16,112 B budget
#   sh build.sh pin <app.bin>   as size, with that APP1 file pinned (what a release build does)
#
# Needs: git, python3, the pi32v2 LLVM (TOOLCHAIN) and Rust (PI32V2_RUST) of upstream's README, upkr a9e56d9 (UPKR),
# and for the tests a host rustc. On macOS add a `stat` that takes -c%s (see README).
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:-$HERE/../../scratch/m79-mb-wifi}
REV=f71b87f2ff37ac857344f54b6c887e8ac5827985
BUDGET=16112
mkdir -p "$WORK"
if [ ! -d "$WORK/mb/.git" ]; then
    git clone -q https://github.com/jvitkauskas/m-bootloader.git "$WORK/mb"
fi
cd "$WORK/mb"
git checkout -q -f "$REV" && git clean -qfdx -e build
git apply "$HERE/wifi-menu.patch"
(cd "$HERE/overlay" && find . -type f) | while read -r f; do mkdir -p "$(dirname "$f")"; cp "$HERE/overlay/$f" "$f"; done
cmd=${1:-size}
case "$cmd" in
    pin) python3 tools/wifi_slot.py pin "$2" ;;
esac
size() {
    make -j4 build/fm1/uboot.boot >/dev/null
    python3 - "$BUDGET" <<'PY'
import json, sys
s = json.load(open('build/fm1/size.json'))
b = int(sys.argv[1])
print(f"payload {s['payload_bytes']} B of {b} B budget, {b - s['payload_bytes']} B left (v3.1 alone: 14149 B)")
sys.exit(0 if s['payload_bytes'] <= b else 1)
PY
}
case "$cmd" in
    size|pin) size ;;
    test) make test ;;
    test-mac)
        git apply "$HERE/macos-host-tests.patch"
        python3 tests/wifi_slot_test.py
        for set in "host" "boot_sim platform_sim" "boot_sim platform_sim smk" "boot_sim platform_sim test_requests" \
            "boot_sim platform_sim midi_mode mu_test_app_ram" "boot_sim platform_sim midi_mode mu_test_app_ram smk" \
            "boot_sim platform_sim lifecycle_test" "mu_test_app_ram" "mu_test_app_ram smk"; do
            echo "== $set"; sh "$HERE/macos-host-tests.sh" $set
        done ;;
    *) echo "usage: sh build.sh test|test-mac|size|pin <app.bin>" >&2; exit 2 ;;
esac
