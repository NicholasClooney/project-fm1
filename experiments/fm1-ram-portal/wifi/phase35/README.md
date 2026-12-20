# Phase 3.5 · RAM-only transport probe

[Steps 2 and 3](../../docs/development/phase35-upload.md) extend the verified 4 KiB baseline over plaintext HTTP. Choose a generated pattern from the table below or select a local file of 1…1,048,576 bytes. Selection alone sends nothing. Use only non-sensitive test data on an isolated LAN and explicitly start the transfer. Check progress, rate and elapsed time. Only matching byte counts and CRC32 values confirm success. A lost reply is unconfirmed. Cancel and retry from zero, rescan for a new session after a 403.

The device treats the stream as opaque bytes. No hardware acceptance, real package support, Flash access, install or payload execution. A CRC detects transport errors only. The QR fragment is a short-lived key visible to anyone observing the request on the LAN.

## Compare upload sizes

Start at 4 KiB and step up one row at a time. Each preset repeats bytes 0 through 255, stopping at the exact length. Compare the two last rows to isolate a one-byte difference. A local file has its own CRC32.

| Preset | Bytes | CRC32 |
| --- | ---: | --- |
| 4 KiB | 4096 | `a2912082` |
| 200 KiB | 204800 | `fa8191cc` |
| 256 KiB | 262144 | `c790bff6` |
| 512 KiB | 524288 | `d743a794` |
| 768 KiB | 786432 | `cbd1187d` |
| 1 MiB − 1 B | 1048575 | `04a8505f` |
| 1 MiB | 1048576 | `04d0e435` |

Record the size, browser count, device screen count or state, elapsed time and final message. Omit keys and file details. “浏览器已发送” measures local XHR progress. The device screen tracks receiver progress. Even a full bar or count leaves the transfer unconfirmed until “设备回执校验成功” appears.

Read the FM1 footer beside the IP address. It refreshes at most twice a second.

- The count shows body bytes consumed by the receiver over the declared total. `RX idle` counts seconds since the last consumed byte or request acceptance. If it rises below the total, record the stopping count and any `Early FIN`, `TCP lost`, `Excess data` or `RX timeout` before retrying.
- At full count, compare the device CRC32 with the table. `Reply queueing` (M65 `Reply queue`) means the device is queuing the receipt. `Reply queued` (M65 `Reply Done`) means it queued the whole reply locally. A quick reply can skip the visible queue stage. Neither proves browser delivery. If the browser still waits, record the reply state, including `Reply lost` or `TX timeout`.
- The last result stays until the next accepted upload. On Wi-Fi loss the probe clears HTTP and TCP state and turns off the radio before showing the snapshot with the last IP. Press REC to exit and start a new session. See the [offline USB diagnostics prototype](usb-debug/README.md) for separate host-side checks.

## Read the receipt diagnostics

M65 used `Connection: close` without a response length. The browser needed the end of the stream to delimit the body. M70 keeps `Connection: close` and supplies the exact response `Content-Length` in bytes. For a receipt this counts the JSON body, even for a 1 MiB upload. The browser can recognize a complete body before the connection closes.

The 120 s timeout covers the whole request. “浏览器发送超时” means the browser had yet to report all bytes. Record the last stage reached on each side.

- **Device queued** (M65 `Reply Done`). The local TCP stack accepted the reply. This says nothing about whether the browser received or validated it.
- **Browser waiting for headers** (“等待设备回执响应头超时” on timeout). The browser reports the upload sent but has yet to expose response headers.
- **Browser waiting for the body** (“等待完整回执正文超时” on timeout). Headers arrived. The browser still needs the complete response before it can check the receipt.
- **Verification**. Only accept a successful response for the current request at the same origin’s `/probe` endpoint. Check the receipt byte count and all eight CRC32 digits against the selected data. A stale response, invalid receipt, mismatch or timeout leaves the transfer unconfirmed. Retry from zero.

### Reported M65 hardware runs

At 256 KiB the screen showed `262144/262144`, `Reply Done` and a reported CRC reading of `790bff6`. Those seven digits match the suffix of the preset’s `c790bff6`. At both 256 and 768 KiB the browser sometimes kept waiting after `Reply Done`. The 1 MiB minus one byte run succeeded. The browser also confirmed the full 1 MiB receipt with `1048576` bytes and CRC32 `04d0e435`.

An earlier M64 hardware run reportedly waited nearly 120 s at 1 MiB. The observations leave the cause of the waits open. M70 framing and diagnostics still need hardware validation.

## Run offline from the experiment root

Use Rust with edition 2024 support and Python with Playwright installed (tested with Python 3.13 and Playwright 1.66.1). The headless test defaults to Google Chrome under macOS /Applications. Set `CHROME` to the browser executable elsewhere.

```sh
python3 -B wifi/phase35/check.py
export TOOLCHAIN=/absolute/path/to/pi32v2-llvm/pi32v2-llvm-23.1.8-1-macos-arm64
export PI32V2_RUST=/absolute/path/to/pi32v2-rust/pi32v2-rust-1.100.1-1-macos-arm64
python3 -B wifi/phase35/build.py
```

The host check compares five zlib vectors, runs unchanged Phase 02 tests, receiver and transport tests including the real TCP FIN regression, then passes a loopback executable to the headless browser. Only the host uses a dummy key.

## PI32v2 toolchain setup (macOS arm64)

Two unofficial archives, used for every measured build here. Download with `gh` (or `curl -LO` from the release page), check them against the release's `SHA256SUMS`, extract each into its own empty directory (`mkdir llvm rust`), and set two environment variables to the extracted folders.

| | Release | Archive | SHA-256 |
|---|---|---|---|
| LLVM/LLD 23.1.8-1 | [pi32v2-llvm `pi32v2-23.1.8-1`](https://github.com/jvitkauskas/pi32v2-llvm/releases/tag/pi32v2-23.1.8-1) | `pi32v2-llvm-23.1.8-1-macos-arm64.tar.xz` (35,521,368 B) | `4cdac5ab4a651c641ce163ac88546978f36d7e73c9db084a4231b302da6c91b3` |
| Rust 1.100.1-1 | [pi32v2-rust `pi32v2-1.100.1-1`](https://github.com/jvitkauskas/pi32v2-rust/releases/tag/pi32v2-1.100.1-1) | `pi32v2-rust-1.100.1-1-macos-arm64.tar.xz` (79,086,388 B) | `d50080c311c9672671ddec76a5765dab2338c653252314a1ca0852fa21b854f4` |

```sh
cd experiments/fm1-ram-portal/scratch/tc      # gitignored; Linux or Intel Mac: take the matching archive name
mkdir dl llvm rust
gh release download pi32v2-23.1.8-1 -R jvitkauskas/pi32v2-llvm -p 'pi32v2-llvm-23.1.8-1-macos-arm64.tar.xz' -p SHA256SUMS --dir dl
shasum -a 256 dl/pi32v2-llvm-23.1.8-1-macos-arm64.tar.xz     # compare with the table (or SHA256SUMS)
tar -xJf dl/pi32v2-llvm-23.1.8-1-macos-arm64.tar.xz -C llvm
# the same for pi32v2-1.100.1-1 from pi32v2-rust, extracting into rust/
export TOOLCHAIN="$PWD/llvm/pi32v2-llvm-23.1.8-1-macos-arm64"
export PI32V2_RUST="$PWD/rust/pi32v2-rust-1.100.1-1-macos-arm64"
```

Each archive unpacks to one folder; the variables point at that folder, as absolute paths. The Rust tree carries its vendored crates (`lib/rustlib/src/rust/library/vendor`), so the build needs no network. On macOS, if Gatekeeper blocks a tool, run `xattr -dr com.apple.quarantine llvm rust` (a `gh` or `curl` download usually has no quarantine flag). Newer releases exist (LLVM `23.1.8-3`, Rust `1.100.1-2`); the numbers in these READMEs were measured with the pair above, so use it when comparing sizes. Several worktrees can share one toolchain through the two variables.

## What changed from Backup 02

Backup's anonymous 1…204800-byte probe returned a checksum. This overlay retains TCP rings, Wi-Fi, QR, REC and `wire::update`. It drops raw Backup and UDP probe handling. A single shared parser adapts Phase 03 field and decimal checks for public `GET /` with no body and `POST /probe` with the current non-placeholder X-FM1 key and a decimal Content-Length from 1 to 1048576. Headers including the terminator fit in 2048 bytes. Duplicate fields, Transfer-Encoding and buffered excess fail.

While a POST owns the receiver, another complete non-GET header within the limit gets 409 before route or key checks. Retry once the owner releases the slot. A 409 says nothing about the key. A 403 calls for a fresh QR scan.

The staged TCP module includes `peer_fin.rs` so HTTP can detect a truncated header even while the receive ring holds unread bytes. The existing `eof` still requires an empty ring. A FIN alone cannot rule out a complete buffered request.

Each slice updates the running CRC from all ones, then is discarded. Consuming exactly the declared length permits one receipt. The 4 KiB browser pattern yields `{"bytes":4096,"crc32":"a2912082"}`. The 200 KiB and 1 MiB patterns yield `fa8191cc` and `04d0e435`. Other bodies yield their own CRC. The browser must verify both fields.

## Link checks

[Phase 03 sizing helpers](../phase3/SIZING.md) stage committed Backup blobs under scratch, skip local configuration and measure two offline `make build/fm1/wifi.app` links with a private vendored Cargo home. Only the second tree gets the overlay. Both check APP1, allocated section bounds and the embedded page. The overlay also checks the session slot, request and receipt literals and live receiver functions and server after LTO. Missing tools or failed checks leave fit unproven. Never launch either output.

Slot [0x01C30000, 0x01C7F000) includes initialized data, BSS and stacks (16384 + 1024). Stack peak is unknown. DMA uses [0x01C16800, 0x01C20000) separately. Linked totals already include 2 × (8192 RX + 4096 TX), one 3072-byte scratch and one server containing one 12-byte receiver (expected length, count, CRC) on PI32v2.

## Steps 2 and 3 after the session race fix at df2ad5e

The default check passed Phase 02 (1), receiver (5), Rust 2021 transport (7) and Rust 2024 transport (the same seven plus the real TCP FIN regression). It covered five zlib vectors, split input, ring wrap, short writes, slot changes, timeout, disconnect and restart.

Loopback and 390 px headless Chrome passed with a dummy key and generated in-memory files only. Checks covered all presets, explicit send, files at 1 and 1,048,576 bytes, rejection at 0 and 1,048,577, corrupt receipts, lost replies, cancellation, late callbacks, full retry and rescan. Browser progress measures client upload activity. Only a matching receipt confirms consumption.

At `df2ad5e`, changing the QR fragment clears the file and resets the preset. Each send checks the session, preset and File identity again after asynchronous reads. The browser regression released a pending read before the queued change event, replaced a file with another of equal size and switched presets. No stale read started a POST. Changing the selection or session aborted a live request. Delayed success and progress callbacks left the new selection unconfirmed with empty stats. Malformed and placeholder keys blocked sends. A well-formed stale key received 403. Aborting cannot retract bytes already transmitted.

Paired offline links used M37 LLVM/LLD 23.1.8-1, PI32v2 Rust 1.100.1-1 and Cargo 1.90.0 with RUST_OPT=z, fat LTO and section GC. APP1 retained the page, session slot, request and receipt markers. The linked receiver start and finish functions occupy 196 and 260 bytes. SERVER occupies 192 bytes in BSS including the 12-byte receiver. Section deltas include all globals and alignment.

The earlier `58d4033` column predates the browser race fix. That APP1 grew by 1,256 bytes relative to that build. Deltas below compare `df2ad5e` with its paired Backup 02 link.

| Bytes | Backup 02 | Earlier 58d4033 | Current df2ad5e | Current − Backup |
|---|---:|---:|---:|---:|
| .text | 77,832 | 78,136 | 79,392 | +1,560 |
| .bss | 165,304 | 164,968 | 164,968 | −336 |
| .stacks | 17,408 | 17,408 | 17,408 | 0 |
| .dma | 3,328 | 3,328 | 3,328 | 0 |
| Slot free | 63,040 | 63,072 | 61,816 | −1,224 |
| Low free | 35,584 | 35,584 | 35,584 | 0 |
| APP1 | 77,840 | 78,144 | 79,400 | +1,560 |
| APP1 rounded to 4 KiB | 81,920 | 81,920 | 81,920 | 0 |
| Raw LZMA1 | 47,752 | 47,492 | 47,886 | +134 |
| Raw LZMA1 rounded to 4 KiB | 49,152 | 49,152 | 49,152 | 0 |

The links establish static fit only. Stack peak, actual Wi-Fi throughput, QR scanning, REC and device behavior remain unverified. Synthetic preflight is deferred.

## Verified 4 KiB baseline at 2a488b5 (preserved at 1886a96)

With Python 3.13 and Playwright 1.66.1 (set `CHROME` to override the macOS Google Chrome path), the 1 Phase 02, 4 receiver and 5 transport tests passed, including the legacy probe comparison. Loopback and the 390 px headless browser passed.

M37 tools LLVM/LLD 23.1.8-1, PI32v2 Rust 1.100.1-1 and Cargo 1.90.0 produced these paired results with RUST_OPT=z, fat LTO and section GC. The actual page, dispatch and receipt checks passed. The linked SERVER object occupies 188 bytes including both slots and the receiver. The BSS delta covers the entire section.

| Bytes | Backup 02 | Step 1 | Delta |
|---|---:|---:|---:|
| .text | 77,832 | 75,536 | −2,296 |
| .bss | 165,304 | 164,776 | −528 |
| .stacks | 17,408 | 17,408 | 0 |
| .dma | 3,328 | 3,328 | 0 |
| Slot free | 63,040 | 65,864 | +2,824 |
| Low free | 35,584 | 35,584 | 0 |
| APP1 | 77,840 | 75,544 | −2,296 |
| APP1 rounded to 4 KiB | 81,920 | 77,824 | −4,096 |
| Raw LZMA1 | 47,752 | 46,385 | −1,367 |
| Raw LZMA1 rounded to 4 KiB | 49,152 | 49,152 | 0 |

These are offline measurements. QR scanning, Wi-Fi delivery, REC responsiveness and runtime stack usage remain unverified on hardware.

## FIN regression at 7f7ad1a

The default check passed Phase 02 (1), receiver (4), Rust 2021 transport (5), Rust 2024 transport with `--cfg device_tcp` (the same five plus `device::fin_with_unread_ring`), loopback and 390 px headless Chrome. The ordinary host still builds with Rust 2021. The real TCP module runs in memory. With unread bytes after FIN, the 10-byte incomplete header returned 400 on the next poll. With Content-Length 4096, bodies of 4095, 4096 and 4097 bytes returned 400, 200 with the expected receipt, and 400 respectively.

The same M37 tools and paired Backup baseline above produced the following results. Page, dispatch and receipt survived LTO. Start and finish measured 184 and 152 bytes, SERVER 188 bytes. Stack peak and hardware behavior remain unknown.

| Bytes | Backup 02 | FIN fix | Delta |
|---|---:|---:|---:|
| .text | 77,832 | 75,424 | −2,408 |
| .bss | 165,304 | 164,776 | −528 |
| .stacks | 17,408 | 17,408 | 0 |
| .dma | 3,328 | 3,328 | 0 |
| Slot free | 63,040 | 65,976 | +2,936 |
| Low free | 35,584 | 35,584 | 0 |
| APP1 | 77,840 | 75,432 | −2,408 |
| APP1 rounded to 4 KiB | 81,920 | 77,824 | −4,096 |
| Raw LZMA1 | 47,752 | 46,386 | −1,366 |
| Raw LZMA1 rounded to 4 KiB | 49,152 | 49,152 | 0 |
