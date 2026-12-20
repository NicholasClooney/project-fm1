# Optional BLE-MIDI study

The Rust bridge is a standalone no_std crate. It is not in the Wi-Fi RAM image.
It converts FM-1 USB-MIDI event words into a 5- or 269-byte SysEx body and
encodes a five-byte reply into three event words. The receiver checks framing,
not identity, CRC or sequence. Pass complete messages to the same protocol
handler as UDP. The caller owns a 269-byte buffer and one Receiver per link.

Run from here with the same Linux Rust and LLVM toolchains as the Wi-Fi build,
a host C compiler and a checkout of https://github.com/charlesvestal/fm1-base

    FM1_BASE=/path/to/fm1-base TOOLCHAIN=/path/to/pi32v2-llvm \
      PI32V2_RUST=/path/to/pi32v2-rust HOST_RUSTC=/path/to/host/bin/rustc sh run.sh

Host tests passed for 5 and 269 bytes, every BLE value capacity from 20 to
244 bytes (450 round trips through the actual C codec), interleaved realtime
events, reset, overflow and invalid transmit data. Upstream random tests
passed (20,050 events in 803 packets). The C shim is for host tests only.

PI32v2 LLVM -Oz compiled ble_midi.c to 1,256 text bytes. Rust -C opt-level=z
produced 302 text bytes for Receiver and reply. No undefined symbols in either
object. The generic encode function used for host fixtures is not instantiated
in that Rust object. These unlinked sizes exclude the radio, controller,
GATT, pairing, IRQ glue, queues and application. They cannot predict dual
transport image size.

For full integration see bt/ble/ble.h. The driver in ble_hw_wl82.c uses
IRQs 45 and 29. Implement ble_app_midi_in with a single-producer queue,
drain from the main loop using Receiver::push and enqueue all three reply
words atomically for ble_app_midi_peek/pop. Reset the parser and queues on
disconnect and overrun. Validate interrupt ownership, radio initialization,
coexistence and teardown on hardware before enabling it in a RAM app.
No advertising, connection or firmware write was attempted.

SHA-256 of the external source files tested

    375dc71f1a7ecd250768429c3a9ef2b0d437a26ba8da2077a84ac2735344dc98  bt/ble/ble_midi.c
    92620e71af78f19131c158aa54c1dbea27cd8c6f368d832e51d4591c3cf61d3a  bt/ble/ble_midi.h
    6275d480ec67d88271f6aae2bd91a267e29d9417c325cb6aa53b01cf8e8b9cc9  bt/ble/ble_cfg.h
    633e96c379bde93256c599a7c6b577f8ec3d3a7fc14b9acef30fff02ff1bb4cc  tests/bt/ble_midi_test.c
