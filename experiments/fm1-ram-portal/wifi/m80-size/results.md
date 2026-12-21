# M80 size variants (worker A): measured data

Every number is a real link on PI32v2 LLVM 23.1.8-1 / Rust 1.100.1-1 (fat LTO, `-Oz`-class, `panic=immediate-abort`, no `fmt`: the default build already has those). Sizes are the APP1 file in bytes; the change is against the default build of the same mode. Default: write **94,312** B, dry **98,464** B; `.bss` 164,784 B; slot limit 126,976 B (0x1F000). Hashes of both defaults match M79 (`183eb92c...` dry, `008b5c4b...` write). Nothing ran on a device: every behaviour column is a prediction from the source.

Reproduce: `python3 -B wifi/m80-size/build_variant.py --opt NAME[,NAME] [--write]` (outputs in `scratch/m80/`), `python3 -B wifi/m80-size/measure_all.py --only a,b` or `--combo a,b+c`, `python3 -B wifi/m80-size/sizemap.py ELF`, `python3 -B wifi/m80-size/check.py`. Effort: XS under 10 lines of patch, S a small patch.

## Single options

| Option | What | APP1 write | APP1 dry | .bss (write) | Risk | Effort | Breaks | Safe for v1 |
|---|---|---:|---:|---:|---|---|---|---|
| `size-attrs` | every `optimize(speed)` becomes `optimize(size)` (crypto, TCP, radio, canvas) | -14,712 | -15,060 | +0 | high (RF register timing, PBKDF2 time) | XS | possible radio calibration or join failure; slower key derivation and TCP | no, until a device run proves the radio |
| `server-bss` | SERVER (receiver, session, dry shadow) moved from .data to .bss, built in place at start and after each session | -5,700 | -9,604 | +5,676 | low | S | nothing; +5.7 KiB (write) / +9.8 KiB (dry) .bss, stack frame unchanged (run 7,924 B vs 7,968 B) | yes |
| `size-attrs-rf` | `optimize(speed)` to size in `fm1_ble_rf.rs` (radio program executor) | -5,644 | -5,640 | +4 | high (RF timing) | XS | possible radio failure | no |
| `one-font` | `Face::Big` draws with the small font; FONT_B tables drop | -4,320 | -4,320 | +0 | low | XS | text looks smaller; layout metrics reused, needs a visual check | maybe |
| `no-diag` | drop the end-of-session summary: log line and `screens::summary` | -4,200 | -4,676 | +0 | low | XS | the diagnostic summary screen after REC | yes |
| `link-o2` | LTO codegen `--plugin-opt=O2` instead of O3 | -3,420 | -3,420 | +4 | low-med (different code, same source; device test) | XS | nothing by design; codegen change, retest radio join and an upload | yes, after one device pass |
| `no-typing` | no on-screen SSID and password typing | -2,548 | -2,444 | +4 | low | XS | first-run typing; needs the config record or `launch.py` values | no, unless the config sector is the only path |
| `no-log` | `log!` compiled out | -2,212 | -2,516 | +4 | low | XS | post-run log (`tools/applog.py`) and its texts; crash handler text stays | v1 maybe: loses the main debug channel |
| `page-gz` | page stored gzip (level 9, mtime 0), served with `Content-Encoding: gzip` | -1,680 | -1,628 | +0 | low | S | clients without gzip (curl without `--compressed`); every browser inflates it | yes |
| `size-attrs-crypto` | `optimize(speed)` to size in `sha1hw.rs` and `wifi_crypto.rs` | -1,600 | -2,100 | +0 | med (join slower; PBKDF2 4096 rounds) | XS | slower join | device test |
| `outliner` | `-mllvm -enable-machine-outliner=always` at link | -1,360 | -1,400 | +0 | low-med (call overhead, new code shapes) | XS | nothing by design; slightly slower | yes, after one device pass |
| `inline-0` | `-inline-minsize-hint-threshold=0 -inline-threshold=0` at link (default 50) | -1,352 | -1,368 | +0 | low-med | XS | nothing by design; slower | yes, after one device pass |
| `size-attrs-wcrypto` | `optimize(speed)` to size in `wifi_crypto.rs` | -1,092 | -1,592 | +4 | med | XS | slower join | device test |
| `size-attrs-tcp` | `optimize(speed)` to size in `tcp.rs` | -1,048 | -1,432 | +0 | med (upload throughput) | XS | slower TCP | device test |
| `size-attrs-canvas` | `optimize(speed)` to size in `kit/canvas.rs` | -916 | -916 | +4 | low | XS | slower screen refresh | yes |
| `conns-1` | one TCP connection instead of two | -664 | -1,120 | -12,376 | med-high (a browser's second connection is refused or evicts) | S | stalled upload risk | device test, RAM only |
| `no-qr` | portal shows `http://IP/#KEY` as text instead of a QR | -644 | -860 | +4 | low | S | scan-to-open; the user types the URL and key | no (QR is the intended UX) |
| `size-attrs-sha1hw` | `optimize(speed)` to size in `sha1hw.rs` | -392 | -392 | +0 | med | XS | slower SHA-1 | device test |
| `size-attrs-net` | `optimize(speed)` to size in `net.rs` | -340 | -624 | +4 | med | XS | slower frame path | device test |
| `page-min` | page: strip indentation and blank lines | -100 | -100 | +4 | low | XS | nothing | yes (tiny gain) |
| `state-trim` | remove the Wi-Fi list, heard-AP table and two 4 KiB file buffers from `STATE` (unused here) | -88 | -492 | -10,960 | low | S | nothing; RAM only | yes |
| `mergefunc` | `-enable-merge-functions` | -60 | -60 | +4 | low | XS | 60 B | no gain |
| `size-attrs-ble` | `optimize(speed)` to size in `fm1_ble.rs` | -20 | -8 | +4 | low | XS | none measurable | yes (no gain) |
| `size-attrs-mem` | `optimize(speed)` to size in `kit/mem.rs` | +0 | +0 | +0 | low | XS | no change | no gain |
| `size-attrs-pixel` | `optimize(speed)` to size in `kit/pixel.rs` | +0 | +0 | +0 | low | XS | no change | no gain |
| `icf` | `--icf=all` | +0 | +0 | +0 | low | XS | no effect | no gain |
| `tcp-rxb-4k` | TCP receive buffer 4096 per connection (8192) | +0 | +0 | -8,192 | med (throughput) | XS | slower upload | device test, RAM only |
| `size-attrs-wifi` | `optimize(speed)` to size in `fm1_wifi.rs` | +100 | +100 | +4 | low | XS | bigger | no |
| `inline-150` | inline minsize hint 150 | +1,648 | +972 | +0 | low | XS | bigger | no |
| `link-o1` | LTO codegen `--plugin-opt=O1` | +2,360 | +2,616 | +240 | low | XS | bigger than O3 | no |
| `opt-s` | RUST_OPT=s instead of z | +2,580 | +2,432 | +4 | low | XS | bigger than z | no |
| `size-attrs-rfcal` | `optimize(speed)` to size in `fm1_rf_cal.rs` | +2,780 | +2,780 | +4 | high; also gets bigger (+2.8 KiB) | XS | worse | no |
| `opt-2` | RUST_OPT=2 | n/a | n/a | n/a | - | XS | does not fit the slot: .bss and .stacks overflow | no |
| `link-oz` | `--plugin-opt=Oz` | n/a | n/a | n/a | - | XS | lld accepts only a number (O0 to O3): not linkable | no |

Notes: `.bss` jumps of 4 B are link alignment. A single option's saving is not additive with the others: LTO inlining changes (the speed attributes alone sum to about -9 KiB, together -14.7 KiB).

## Combinations

| Combo | APP1 write | vs default | APP1 dry | vs default | .bss write | slot free write |
|---|---:|---:|---:|---:|---:|---:|
| T0 server-bss+page-gz+link-o2+outliner+inline-0 (no RAM trim) | 81,168 | -13,144 | 81,404 | -17,060 | 170,456 | 54,560 |
| T1 = T0 + state-trim (no feature lost) | 81,264 | -13,048 | 80,820 | -17,644 | 159,496 | 65,424 |
| T2 = T1 + no-log + no-diag | 74,928 | -19,384 | 74,908 | -23,556 | 159,496 | 71,760 |
| T3 = T2 + no-qr + no-typing + one-font | 67,720 | -26,592 | 67,740 | -30,724 | 159,496 | 78,968 |
| T4 = T3 + size-attrs-crypto + size-attrs-tcp | 66,040 | -28,272 | 65,992 | -32,472 | 159,496 | 80,648 |
| T5 = T3 + size-attrs (all speed attributes) | 58,288 | -36,024 | 58,420 | -40,044 | 159,496 | 88,400 |

## Where the bytes are (default write build)

Fat LTO inlines most small functions into `App::run` (17 KiB), so a symbol table is coarse; the marginal numbers above are the reliable per-feature cost. `sizemap.py` prints groups and top symbols. Default write build, `.text` 94,304 B including rodata and `.data`:

| Piece | Bytes (approx) | Source |
|---|---:|---|
| `App::run` (join, serve loop, screens, inlined helpers) | 16,800 | symbol |
| radio program executor `Rf::exec` + `before_187` + `PROG` table | 8,400 + 5,400 + 5,800 | symbol |
| `SERVER` (.data with zeros) | 5,672 | symbol; moved by `server-bss` |
| fonts (`FONT_B` 3,747 + `FONT_XS` 2,554 + tables) | ~7,300 | symbol; `one-font` -4,320 |
| QR encoder | ~700 | `no-qr` -644 |
| log texts and TCP/receiver diagnostics (strings ~10.7 KiB in total) | | `no-log` -2,212, `no-diag` -4,200 |
| typing screens and `textentry` | | `no-typing` -2,548 |
| page HTML/JS | 3,330 | `page-gz` -1,680 |
| wifi stack (`wifi_sta`, `wifi_ip`, crypto, sha1hw, frames, net) | ~11,500 | symbol group |
| flasher (receiver, engine, guard, config) | ~3,000 | symbol group |

RAM (`.bss` 164,784 B): `CANVAS` 115,368 B (240x240 RGB565 frame buffer, the biggest single item), `TCP` 24,832, `STATE` 11,060 (8.2 KiB unused file buffers: `state-trim` takes them), `OUT_BYTES` 7,680, `DMA` 3,236, `BUF` 3,072. Shrinking `CANVAS` means banded drawing; not attempted.

## Not done and why

- The radio tables and executor (`PROG`, `Rf::exec`, `before_187`, `AGC`, `ble_rf_tables`, `fm1_rf_cal`, about 25 KiB) are the Wi-Fi radio bring-up. Cutting any of it cannot be judged without a radio test: no variant was made.
- `panic=abort` and no-`fmt` are already in the default build (no `core::fmt` symbol is linked).
- Dropping dry code from the write build (and the reverse) is already so: the mode is compiled in, and the dry-only shadow is the 4 KiB `0xFF` part of `SERVER` (`server-bss` removes it from the dry image: 98,464 to 88,860).
- Smaller QR encoder: the encoder is about 700 B, so replacing it gains less than that.
- `Oz` at link: not accepted by this lld. `opt-level=2`: overflows the slot.
