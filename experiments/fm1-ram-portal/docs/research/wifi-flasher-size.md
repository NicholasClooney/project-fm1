# Wi-Fi flasher size cuts (M80)

Summary: the M79 flasher (write 94,312 B, dry 98,464 B APP1, `.bss` 164,784 B) shrinks by about 40% with no feature lost if the whole APP1 is packed with Upkr behind a 372 B self-extracting stub (write 54,619 B, dry 54,585 B). Without packing, the no-feature-loss stack is about -13 KB (write). Everything here is a real PI32v2 link (pi32v2-llvm 23.1.8-1, pi32v2-rust 1.100.1-1). Nothing ran on a device. The default build and `scratch/m79-final` are unchanged (SHA-256 dry `183eb92c...`, write `008b5c4b...` reproduce).

Data and tools: [wifi/m80-size/results.md](../../wifi/m80-size/results.md) (variants, all 30 single options), [wifi/m80-size/compress/results.md](../../wifi/m80-size/compress/results.md) (packing). Variants are selectable with `wifi/m80-size/build_variant.py --opt a,b [--write]` and `wifi/m80-size/compress/pack.py`; outputs go to `scratch/m80/`.

## Where the bytes are

`App::run` 16.8 KB (inlined), radio executor and tables (`Rf::exec`, `before_187`, `PROG`) about 19.6 KB, fonts about 7.3 KB, `SERVER` static 5.7 KB (almost all zeros), Wi-Fi stack about 11.5 KB, page 3.3 KB, flasher logic about 3 KB, QR about 0.7 KB, log and diagnostic strings about 10 KB. RAM: `CANVAS` frame buffer 115 KB of the 165 KB `.bss`. There is no Wi-Fi firmware blob (the stack is Rust plus radio tables), and stock firmware is the region the flasher overwrites, so it cannot be a source. The default build already has fat LTO, opt-level z, `panic=immediate-abort` and no `core::fmt`.

## Options (bytes saved, write APP1)

| Option | Saved (write / dry) | RAM | Risk | Effort | Breaks | Safe for v1 |
|---|---:|---:|---|---|---|---|
| Pack whole APP1 (Upkr + 372 B stub in slot) | 39,693 / 43,879 | none | medium until a device pass | done | needs a new pin (MB build) | yes, after one device pass; keep plain app as fallback |
| `size-attrs` (all speed to size) | 14,712 / 15,060 | none | high (RF timing, PBKDF2) | XS | maybe radio or join | no |
| `server-bss` | 5,700 / 9,604 | +5.7 KB bss | low | S | nothing | yes |
| `one-font` | 4,320 | none | low | XS | smaller big text | maybe |
| `no-diag` | 4,200 / 4,676 | none | low | XS | end-of-session summary | yes |
| `link-o2` | 3,420 | none | low-med | XS | codegen change | yes, after device pass |
| `no-typing` | 2,548 | none | low | XS | on-screen SSID typing | no |
| `no-log` | 2,212 / 2,516 | none | low | XS | post-run log | maybe |
| `page-gz` | 1,680 | none | low | S | clients without gzip | yes |
| `outliner` | 1,360 | none | low-med | XS | slower | yes, after device pass |
| `inline-0` | 1,352 | none | low-med | XS | slower | yes, after device pass |
| `no-qr` | 644 | none | low | S | scan-to-open | no |
| `state-trim` | 88 / 492 | -10,960 | low | S | nothing | yes |
| `conns-1` | 664 | -12,376 | med-high | S | stalled upload | RAM only, test first |
| `tcp-rxb-4k` | 0 | -8,192 | med | XS | slower upload | RAM only, test first |
| Unpacker in MB | 372 only | none | MB rebuild, 982 B left | high | MB pin changes | no |
| LZMA instead of Upkr | 0 (decoder bigger) | none | | | | no |
| Reuse MB code (flash read, display, CRC) | at most 2.3 KB raw (about 60% after packing) | none | high: no service table in MB, no MB in run-ram | high | breaks standalone | no |
| Wi-Fi blob compression or reuse | 0 (no blob) | none | | | | n/a |
| Compress data parts only | 27,579 to 8,847 B for parts, but needs in-app unpacker | none | med | high | every reader | no (whole image is better) |
| `opt-s`, `link-o1`, `inline-150`, `icf`, `mergefunc`, `opt-2`, `link-oz` | worse or no gain, or does not link or fit | | | | | no |

Single savings are not additive (LTO inlining overlaps). Smaller QR encoder: not worth it, the encoder is about 700 B. The radio tables and executor (about 25 KB) were not touched: cutting them needs a radio test.

## Combinations

Unpacked (write / dry APP1):

| Combo | Write | Dry | Notes |
|---|---:|---:|---|
| Default | 94,312 | 98,464 | |
| T0 = server-bss + page-gz + link-o2 + outliner + inline-0 | 81,168 | 81,404 | no feature lost |
| T1 = T0 + state-trim | 81,264 | 80,820 | no feature lost, .bss 159,496 |
| T2 = T1 + no-log + no-diag | 74,928 | 74,908 | |
| T3 = T2 + no-qr + no-typing + one-font | 67,720 | 67,740 | |
| T5 = T3 + all size-attrs | 58,288 | 58,420 | needs radio test |

Packed (Upkr + stub):

| Combo | Write | Dry |
|---|---:|---:|
| Default packed | 54,619 | 54,585 |
| link-o2 only | 53,268 | 53,213 |
| T1 | 54,321 | 54,026 |
| link-o2 + outliner + inline-0 + state-trim + no-log + no-diag | 50,372 | 50,252 |
| T3 | 45,830 | 45,839 |
| T5 | 41,159 | 41,199 |

Packing overlaps with the no-feature-loss cuts: `server-bss` already packs to 32 B, and a gzip page does not pack again. T1 is only 560 B under the default pack.

## Recommended stack

1. **v1 (safe now):** ship the default build. If a smaller image is wanted before a device pass, nothing here is proven on hardware.
2. **After one device pass:** pack the image with the stub (`pack.py`) and add `link-o2` only (write 53,268 B, no feature lost). Add `state-trim` for RAM (-10,960 B) and `server-bss` only unpacked.
3. **If more is needed:** `no-diag` and `no-log` (about 3.5 to 6 KB packed, lose diagnostics), then `one-font`.
4. **Not for v1:** `size-attrs` (radio timing), `conns-1`, `no-qr`, `no-typing`, unpacker in MB, MB code reuse.

Any different image needs a new pin in the MB build (`PIN_LEN`, `PIN_SHA256`; MB code unchanged). Unverified on a device: the copy and jump into RAM at 0x01C60000, instruction cache behaviour, stack use (about 100 B by disassembly) and unpack time (estimated 0.25 to 0.3 s).
