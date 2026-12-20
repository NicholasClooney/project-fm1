#!/bin/sh
# usage: macos-host-tests.sh <cfg names...>  (x86_64 under Rosetta, for the macOS host)
cfgs=""; name=""
for c in "$@"; do cfgs="$cfgs --cfg $c"; name="$name-$c"; done
out=build/host/x86$name; mkdir -p build/host
rustc --target x86_64-apple-darwin --edition 2024 --crate-name mboot --test -C opt-level=2 -C debuginfo=2 -C overflow-checks=on -C debug-assertions=on -C link-arg=-Wl,-pagezero_size,0x1000 -C link-arg=-Wl,-image_base,0x100000000 $cfgs rust/src/lib.rs -o "$out" 2>&1 | grep -E "^(error|warning)" -A8 | head -60
# Rosetta puts something at the chip RAM address now and then: run again, up to 12 times.
for i in 1 2 3 4 5 6 7 8 9 10 11 12; do
  arch -x86_64 "$out" --test-threads=1 --nocapture > "$out.log" 2>&1
  grep -q "ram == 0x01c0_0000" "$out.log" || break
done
tail -${TAIL:-12} "$out.log"
