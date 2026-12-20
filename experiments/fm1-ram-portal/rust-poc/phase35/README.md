# Phase 3.5 · 4 KiB transport probe

[Step 1](../../docs/development/phase35-upload.md) checks a generated pattern over plaintext HTTP. No hardware acceptance, real package support, Flash access, install or payload execution. A CRC detects transport errors only. The QR fragment is a short-lived key visible to anyone observing the request on the LAN.

## Run offline from the experiment root

```sh
python3 -B rust-poc/phase35/check.py
export TOOLCHAIN=/absolute/path/to/pi32v2-llvm
export PI32V2_RUST=/absolute/path/to/pi32v2-rust
python3 -B rust-poc/phase35/build.py
```

The host check compares two zlib vectors, runs unchanged Phase 02 Rust tests, receiver tests and transport tests, then passes a loopback executable to the headless browser test. Use host Rust with edition 2024 support. Only the host uses a dummy key.

## What changed from Backup 02

Backup's anonymous 1…204800-byte probe returned a checksum. This overlay retains TCP rings, Wi-Fi, QR, REC and `wire::update`. It drops raw Backup and UDP probe handling. A single shared parser adapts Phase 03 field and decimal checks for public `GET /` with no body and `POST /probe` with the current non-placeholder X-FM1 key and Content-Length 4096. Headers including the terminator fit in 2048 bytes. Duplicate fields, Transfer-Encoding and buffered excess fail.

Each slice updates the running CRC from all ones, then is discarded. Exactly 4096 consumed bytes permit one receipt. The browser pattern yields `{"bytes":4096,"crc32":"a2912082"}`. Other bodies of that length yield their own CRC. The browser must verify both fields.

## Link checks

[Phase 03 sizing helpers](../phase3/SIZING.md) stage committed Backup blobs under scratch, skip local configuration and measure two offline `make build/fm1/wifi.app` links with a private vendored Cargo home. Only the second tree gets the overlay. Both check APP1, allocated section bounds and the embedded page. The overlay also checks the session slot, request and receipt literals and live receiver functions and server after LTO. Missing tools or failed checks leave fit unproven. Never launch either output.

Slot [0x01C30000, 0x01C7F000) includes initialized data, BSS and stacks (16384 + 1024). Stack peak is unknown. DMA uses [0x01C16800, 0x01C20000) separately. Linked totals already include 2 × (8192 RX + 4096 TX), one 3072-byte scratch and one server containing one 8-byte receiver on PI32v2.
