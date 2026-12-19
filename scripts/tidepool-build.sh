#!/bin/sh
# Build and test the Tidepool firmware tree from the monorepo root. Build output goes to the subtree's
# gitignored firmware/build/, never into Git. Nothing here flashes an FM1.
#   scripts/tidepool-build.sh host       host simulator
#   scripts/tidepool-build.sh test       host simulator, then every firmware/tests/*.txt script
#   scripts/tidepool-build.sh web        browser emulator (needs emcc on PATH, see docs/development/tidepool-import.md)
#   scripts/tidepool-build.sh bundle     web, then one offline HTML file (tools/tidepool_bundle.py)
#   scripts/tidepool-build.sh installer <release .fwsc> <version> <out dir>   the web installer site
#   scripts/tidepool-build.sh firmware   the real .fwsc (needs the JieLi toolchain and SDK; not exercised here)
# PYTHON: a Python with Pillow (uv sync --frozen in firmware/tidepool/base, with UV_PROJECT_ENVIRONMENT outside the repo)
set -eu
cd "$(dirname "$0")/.."
PYTHON=${PYTHON:-python3}
APP=firmware/tidepool/firmware
BASE=firmware/tidepool/base
[ -f "$BASE/tools/build.py" ] || { echo "fm1-base is missing: git submodule update --init --recursive" >&2; exit 1; }
build() { "$PYTHON" -I "$BASE/tools/build.py" "$APP" "$@"; }
case "${1:-}" in
  host) build --host ;;
  test)
    build --host
    fail=0
    for t in "$APP"/tests/*.txt; do
      n=$(basename "$t" .txt)
      echo "== $t"
      "$APP/build/host/tidepool_host" "$t" "$APP/build/host" > "$APP/build/host/$n.log" 2>&1 || fail=1
      tail -1 "$APP/build/host/$n.log"
    done
    exit $fail ;;
  web) build --web ;;
  bundle) build --web; "$PYTHON" -I tools/tidepool_bundle.py "$APP/build/emu" ;;
  installer)
    "$PYTHON" -I "$BASE/tools/make_site.py" "$APP" "${2:?release .fwsc}" "${3:?version}" "${4:?out dir}" ;;
  firmware) build ;;
  *) sed -n '2,11p' "$0"; exit 2 ;;
esac
