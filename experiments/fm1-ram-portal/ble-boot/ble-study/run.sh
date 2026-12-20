#!/bin/sh
set -eu
cd "$(dirname "$0")"
base="${FM1_BASE:-../../tp/base}"
c="$base/bt/ble"
llvm="${TOOLCHAIN:-../../rust-poc/pi32v2-llvm}/bin"
rust="${PI32V2_RUST:-../../rust-poc/pi32v2-rust}/bin/rustc"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
cc -O2 "$base/tests/bt/ble_midi_test.c" -o "$out/check"
"$out/check"
cc -O2 -I"$c" -c shim.c -o "$out/shim.o"
cc -O2 -c "$c/ble_midi.c" -o "$out/codec.o"
"${HOST_RUSTC:-../../rust-poc/host/bin/rustc}" --edition 2024 --test bridge.rs -C link-arg="$out/shim.o" -C link-arg="$out/codec.o" -o "$out/test"
"$out/test"
"$llvm/clang" --target=pi32v2 -ffreestanding -Oz -c "$c/ble_midi.c" -o "$out/midi.o"
"$rust" --edition 2024 --target pi32v2-unknown-none --crate-type lib -C panic=abort -C opt-level=z --emit=obj bridge.rs -o "$out/bridge.o"
"$llvm/llvm-size" "$out/midi.o" "$out/bridge.o"
"$llvm/llvm-nm" -u "$out/midi.o" "$out/bridge.o"
