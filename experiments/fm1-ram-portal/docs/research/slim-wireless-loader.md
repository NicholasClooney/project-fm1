# Minimal wireless loader sizing (slim)

Summary: `ble-boot/sizing/slim/` is a size fixture for receiving code over BLE MIDI SysEx into RAM, separate from the older A-E experiments in `ble-boot/sizing/bench/`. Findings from the M35 handoff; nothing here ran on a device.

- `python3 ble-boot/sizing/slim/check.py` runs on the host with an array standing in for target RAM: 768 packets, out of order, duplicates, malformed, 96 KiB CRC32 all pass. `bash ble-boot/sizing/slim/test.sh` needs an open PI32v2 LLVM in `rust-poc/pi32v2-llvm/bin` (not bundled) and the `tp/base` build environment. Results: `ble-boot/sizing/slim/bench/results.json`. Never execute the target image.
- Variant D (keeps BLE pairing): 39492 B raw, 25867 B LZMA. Variant E (no pairing): 35636 B raw, 23326 B LZMA. LCD, Wi-Fi and web are off; no APP1 check, signature check, decompressor, full interrupt takeover or real jump included. The 96 KiB buffer is a fixed test size, not a recovery file format.
- Both exceed the whole 16 KiB boot region. M35 recorded 47,525 B compressed for Backup 02. The [Phase 03 comparison](../../rust-poc/phase3/SIZING.md) uses its own paired baseline of 47,752 B. BLE is only worth pursuing with an independent ~32 KiB that also fits verification and boot logic.
- Plan: a native BLE MIDI phone client sends SysEx reusing the 128-byte payload and sequence ACK; first a no-exec loopback to measure throughput. No arbitrary code boot: check authorisation, length, target device, signature and RAM overlap, then disable radio and interrupts before handing over. The measured entry `0x01C28000` plus raw length crosses `0x01C30000`, so a staging area and copy trampoline are needed.
- Preferred direction: add a receive entry to our own Tidepool only, reusing its BLE driver. USB stays the fallback.
