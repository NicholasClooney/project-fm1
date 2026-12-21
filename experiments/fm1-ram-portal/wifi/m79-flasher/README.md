# M79 · Wi-Fi flasher app (v1)

A standalone RAM app (not part of Tidepool): the phase35 Wi-Fi/QR/HTTP stack with the phase3 sector protocol, writing a Tidepool Sleep 3 `.fwsc` into the firmware range. **Never run on hardware yet.** Host tests pass and both modes link for PI32v2 (sizes below); nothing has run on a device. Sleep 3 is the only target.

## Layout and ranges

| Range | Role |
|---|---|
| `[0x00000, 0x04000)` | M-Bootloader area. Always forbidden. |
| `[0x04000, 0x93000)` | Sleep 3 firmware. The only writable range, in 143 sectors of 4096 B. |
| `[0xB9000, 0xD9000)` | The flasher's own 128 KiB slot (where MB keeps it). Always forbidden. |

`guard.rs` checks every erase, program and read before the chip. Forbidden ranges win over the allowed range, a refused call latches the guard until the next `/check`, and wrapped addresses are denied. The package cannot change the policy.

## Build

Needs `TOOLCHAIN` and `PI32V2_RUST` (setup below, also in the [phase35 README](../phase35/README.md)). Run from `experiments/fm1-ram-portal/`.

```sh
python3 -B wifi/m79-flasher/build.py            # dry run (default): reads flash, writes nothing
python3 -B wifi/m79-flasher/build.py --write    # real writes to [0x4000, 0x93000)
python3 -B wifi/m79-flasher/build.py --check    # offline overlay and type check, no toolchain
```

Outputs `scratch/m79-flasher/flasher-dry.app` or `flasher-write.app` (gitignored). The mode is compiled in, shown on the page banner, and named in every reply (`"dry":true`). A page and a device from different builds refuse each other.

To run: copy the app to `wifi/phase2/recovery.app` (gitignored), then use the only launcher, `wifi/phase2/launch.py` (`--run` for `run-ram` at `0x01C30000`). It patches the Wi-Fi config and the session key. The app is linked for `0x01C30000`, the same slot MB loads into, so both ways start the same image.

## Package

Check a package on the host first: `python3 -B wifi/m79-flasher/inspect_pkg.py PACKAGE.fwsc` (SHA-256 against the analyzer's known Sleep 3 hash, `--allow-unknown` otherwise). **Checked against the real Sleep 3 package** (SHA-256 `05e7799f...9f465a`, 616,895 B): `inspect_pkg.py` and the device engine accept it. It is `FM-1_8600`, `flash.bin` (raw, offset `0x400`, length `0x93000`, 20 B prefix, first sector at file offset `0x4414`) plus `ota.bin` (type `0x64`, `0x35ab` B at `0x93400`).

The package engine is `engine.rs`, derived from `phase3/core.rs` (which stays the untouched synthetic profile). Rules: identity `FM-1_` plus 1 to 6 digits (any FM-1 firmware id; other boards and garbage are refused); one or two members, `flash.bin` first, an optional `ota.bin` of at most 128 KiB right after it, whose bounds and CRC-16 are checked but whose bytes are never written; head fields all zero (phase3 fixture) or M-VAVE's `4, 0x200, AC791N`; the head's image length must equal `0x400 + 0x93000` plus the `ota.bin` size, and the file must be 20 B longer (it ends with the last member); padding after the entries is 0x00 or 0xFF. Writes stay inside `[0x4000,0x93000)` by the guard, unchanged. Tests use `fixture_real.py`, a synthetic package in this layout (no real bytes), with 22 defect cases; with `M79_REAL_FWSC=PATH` set, `tests.rs` also runs the real file through the engine.

## Hub picker variant

`build.py --hub` (with or without `--write`) builds the same app with `hub_page.py`'s page: pick FM-1 firmware from the Firmware Hub, see our compatibility verdict, download and check it in the browser, then upload as above. Output `flasher-dry-hub.app` / `flasher-write-hub.app` (+13,552 B). The default page and app are unchanged. Details, schema of the compatibility list and tests: [Hub picker](../../docs/development/hub-picker.md).

## Measured build (PI32v2 LLVM 23.1.8-1, Rust 1.100.1-1)

| | Dry run | `--write` |
|---|---|---|
| App file | 98,464 B | 94,312 B |
| Fits the slot's 126,976 B (0x1F000) | yes, 28,512 B spare | yes, 32,664 B spare |
| `.text` / `.bss` / `.stacks` | 98,456 / 164,784 / 17,408 B | 94,304 / 164,784 / 17,408 B |
| App slot free (of 0x4F000) | 42,936 B | 47,088 B |
| `SERVER` (receiver, session, shadow) | 9,780 B | 5,672 B |
| SHA-256 | `183eb92c...e1afde` | `008b5c4b...05fd48f` |

Stack peak is unmeasured (17,408 B reserved). The hashes are of one build on one machine; rebuild to get yours. `launch.py` accepts both files.

## Wi-Fi config and session key (MB-loaded app)

MB pins the app's length and SHA-256, so nothing can be patched into the app per device. Instead:

- **Config record** in the slot's last sector `[0xD8000, 0xD9000)`, after the pinned length (MB reads only the pinned length, so trailing data is accepted; the app must be at most `0x1F000` = 126,976 B). 113 bytes: magic `FM1WCFG1`, version 1, lengths, SSID[33], password[64], CRC-32 (zlib); the rest `0xFF`. Layout in `config.rs`. The app only reads it; the slot stays forbidden for writes.
- **Precedence:** a valid record wins; otherwise the values `launch.py` patched into the app (`run-ram` path); otherwise the on-screen typing.
- **Session key:** if `launch.py` patched one, it is used; otherwise the app makes 8 base64url characters from the chip RNG (`rng32`, 48 bits) after Wi-Fi is up and shows it in the QR/URL. No key is compiled in. A dead RNG gives "No session key".

Host tool (takes the `wifi.txt` path; output holds the password in clear, mode 600, keep it in `scratch/`):

```sh
python3 -B wifi/m79-flasher/wifi_config.py PATH/wifi.txt --app scratch/m79-flasher/flasher-dry.app --out scratch/m79-flasher/slot.bin
python3 -B wifi/m79-flasher/wifi_config.py PATH/wifi.txt --out scratch/m79-flasher/config-sector.bin   # sector only, for 0xD8000
```

`slot.bin` is the 128 KiB image for `0xB9000`: app, `0xFF` padding, config sector. The pin (`PIN_LEN` = app size, SHA-256 of the app) is unchanged by it. Untested on a device.

## Bootstrap page option (M82)

`bootstrap/build_bootstrap.py` builds (`--hub` for the Hub page) the same app with a tiny device page that loads the UI from a hosted script with a pinned hash. Not the default: [research](../../docs/research/flasher-bootstrap-page.md).

## Protocol and recovery

Page: `POST /check` (whole file) returns `{"id","first","count","dry"}`, then `POST /sector/{id}/{n}` for each sector in order, each answered `{"done","dry","erased","denied"}`. A sector already matching flash is not erased. An interrupted write (power cut, Wi-Fi drop, a failed read-back) leaves a partial image; uploading again repairs it, since `/check` restarts the plan and only differing sectors are rewritten. The flasher's slot and MB are never touched, so the flasher can always start again. Host tests cut power at several points and re-upload.

## Checks

```sh
python3 -B wifi/m79-flasher/check.py
```

Runs `tests.rs` (guard edges, wrong or oversized packages, dry run vs write, interrupted writes), the generated pages and `build.py --check`. Not covered: PI32v2 link size, the platform flash driver under Wi-Fi DMA, real FM-1 timing, the real Sleep 3 package layout.

## Known limits

- The phase3 engine accepts chip `0x856014` only internally, so the chip check is the app's own (`device.rs`); the engine constants are unchanged.
- `Session` and the dry-run shadow add about 10 KiB of BSS to the slot's 61 KiB free; measured only after a PI32v2 build.
- The platform's flash unprotect may clear the status register's block-protect bits (see the block-protection notes).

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

## Keep variants (M81 part B)

New variants that rewrite the flasher into the slot `placements.json` gives for the flashed firmware. The default build above is unchanged. Design, protocol fields (`X-FM1-Keep: lose`, `keep`, `kept`), sizes and limits: [decision](../../docs/decisions/2026-12-21-flasher-self-preserve.md).

- Build: `python3 -B wifi/m79-flasher/build_keep.py [--write] [--placements PLACEMENTS.json]` writes `scratch/m81-flasher/keep-unpacked-{dry,write}.app` (sealed, never commit). `--check` type-checks the overlay.
- Files: `keep.rs` (logic), `keep_env.rs` (device RAM image and reinstall), `keep_table.py` (table to Rust), `keep_seal.py` (seal and `.data` fixup), `guard.keep.rs`, `receiver.keep.rs`, `tests_keep.rs`, `test_keep.py`.
- **For part D (e2e sim):** include `guard.keep.rs` and `receiver.keep.rs` in place of `guard.rs` and `receiver.rs`, add `keep.rs`, and give the sim its own `keep_table` (`lookup`, `SECTORS`, `SLOTS`, `VARIANT`, from `keep_table.py` or by hand) and `keep_env` (`source()`, `config()`). `tests_keep.rs` shows the wiring over a raw NOR model. Send the header `X-FM1-Keep: lose` to accept a loss. `kept:2` means reinstall needed over USB MIDI (the slot at `0xBD000` overlaps the old `0xB9000` copy), not "old flasher untouched"; the Wi-Fi record can be lost too (see the decision).
