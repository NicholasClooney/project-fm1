# M80 · compression results (worker B)

Measured on PI32v2 LLVM 23.1.8-1 / Rust 1.100.1-1 from the default build and worker A's variants ([A's results](../results.md)); defaults reproduce the M79 hashes (`183eb92c...` dry, `008b5c4b...` write). Sizes are the APP1 file in bytes. Nothing ran on a device: the stub is linked, its unpacker is round-tripped on the host (same C source, against `upkr -d`), and its layout is checked against the linker symbols. Not covered: the copy and jump on the chip, instruction cache behaviour, real timing.

## Answer in one line

Packing the whole image with Upkr behind a 372 B stub takes the default flasher from **98,464 to 54,585 B (dry, -44.6%)** and **94,312 to 54,619 B (write, -42.1%)**, with no change to MB, no source change in the app, and one new pin. It is by far the biggest single cut, and it overlaps most of worker A's cuts instead of adding to them.

## Options

| # | Option | Bytes saved (write / dry) | Risk | Effort | What it breaks | Safe for v1 |
|---|---|---|---|---|---|---|
| 1a | **Self-extracting stub in the slot** (`pack.py`), whole image, Upkr -9 -p 2 | **39,693 / 43,879** (file 54,619 / 54,585) | medium until a device run: new code on the load path, unverified on silicon | done (S) | nothing in the app. New pin, so a new MB build with the pin constants only. Unpack time added (estimate below) | yes, after one device pass; keep the plain app as the fallback pin |
| 1b | Unpacker in MB (`unpack_stage1` is already there) | stub 372 B more (file about 54.2 KB) | high: MB changes, and MB has 982 B left with the WIFI item | M | an MB rebuild and reflash; the run-ram path has no MB | no |
| 1c | LZMA instead of Upkr | pack -600 B, decoder larger than the 314 B Upkr one (estimate, not built): no gain | | M | | no |
| 1d | Call filter before packing (as stage 1) | -160 B pack, about +50 B code | low | XS | | no (0.2%) |
| 2 | Reuse MB code (display driver, flash read/SPI, CRC) by calling into it | at most 2,337 / 2,021 raw; about 60% of that packed (estimate) | high | L | run-ram has no MB in RAM, so there would be two images; the addresses are private to one MB build and MB has no service table; the app must not write below `0x01C0A800` | no |
| 3 | Wi-Fi blob compress or reuse from stock | 0 | | | There is no Wi-Fi firmware blob in the image: the stack is Rust source (about 11.5 KB of code), the radio setup is code and tables (`PROG` 5,795 B, `AGC` 512, `wlc HI` 1,130 and `C` 565). The stock firmware range is what the flasher overwrites, so it cannot be a source | n/a |
| 4a | Compress only the page (gzip, served `Content-Encoding: gzip`) | 1,680 / 1,628 | low | done by A as `page-gz` | clients without gzip | yes, but not with 1a (see below) |
| 4b | Compress only data parts (fonts, RF tables, page, `SERVER`) with an in-app unpacker | up to 18,732 raw (table below) minus unpacker 330 B and a RAM buffer; `SERVER` alone is 9,748 | medium: touches every reader of those tables | L | each part's reader | no: one whole-image stream beats it |

Whole image beats parts: one stream, one 372 B unpacker, nothing in the app changes, and the code (65 KB of the 98 KB) compresses too. Parts only win if whole-image unpack time or the high RAM region is unacceptable.

## Whole image, default and A's variants

| Build | Raw APP1 write | Packed write | Raw APP1 dry | Packed dry |
|---|---:|---:|---:|---:|
| default | 94,312 | **54,619** | 98,464 | **54,585** |
| `link-o2` | 90,892 | **53,268** | 95,044 | **53,213** |
| `server-bss` | 88,612 | 54,666 | 88,860 | 54,594 |
| T1: `server-bss,page-gz,link-o2,outliner,inline-0,state-trim` | 81,264 | 54,321 | 80,820 | 54,026 |
| `link-o2,outliner,inline-0,state-trim` | 88,520 | 54,111 | 92,184 | 53,811 |
| the same `+no-log,no-diag` | 82,212 | 50,372 | 86,104 | 50,252 |
| T3 (`+no-qr,no-typing,one-font`, T1 base) | 67,720 | 45,830 | 67,740 | 45,839 |
| the `link-o2` base `+no-log,no-diag,no-qr,no-typing,one-font` | 75,052 | 45,617 | 78,940 | 45,488 |
| T5 (T3 + `size-attrs`) | 58,288 | 41,159 | 58,420 | 41,199 |
| the `link-o2` base with `size-attrs` | 65,756 | 41,050 | 69,576 | 40,882 |

Reading it:
- Packing ends most of A's no-feature-loss cuts. `server-bss` and `page-gz` save nothing under 1a: `SERVER` packs to 32 B already, and a gzip page does not pack again (the plain page packs to 1,585 B, gzip to about 1,640). `outliner` and `inline-0` make the code more repetitive-hostile: T1 is only 560 B under the default pack. Use packing with `link-o2` alone (53.2 KB) and add feature cuts only when they are wanted for themselves.
- Dropping features (`no-log`, `no-diag`, `no-qr`, `no-typing`, `one-font`) still saves in proportion to their packed size, about 3.5 to 8 KB, and `size-attrs` about 4.7 KB more; those carry A's risk columns.
- Everything fits the slot (126,976 B) by a wide margin before and after; the point of packing is the file, not the RAM: the unpacked image needs the same RAM as before (`.bss` unchanged, the pack sits in the old `.bss` area `0x01C60000` to `0x01C6D509` and the stub's 641 B table after it, all cleared or overwritten by `app_start`).

## What the stub costs

| | Bytes |
|---|---:|
| stage A (copy) | 38 |
| stage B: frame and jump (`jump.S`) | 20 |
| `sfx_unpack` + Upkr unpacker | 314 |
| total stub (code, no pack) | 372 |
| RAM table, `in`, `state` (in the old `.bss`) | 649 |

Unpack time, estimated and not measured: 542,789 `bit()` calls for the dry image, about 25 instructions each, about 14 M instructions, roughly 0.25 to 0.3 s at 48 to 60 MHz. MB reads and hashes 44% fewer bytes, which should offset most of it. Measure on a device before relying on it.

## Parts alone (Upkr -p 2, the data the map names)

| Part | Raw | Packed |
|---|---:|---:|
| `SERVER` (receiver, session, shadow; 4,101 B of `0xFF`, 5,671 zeros) | 9,780 | 32 |
| RF `PROG` table | 5,795 | 2,504 |
| font B | 3,747 | 2,258 |
| page HTML/JS | 3,271 | 1,585 |
| font XS | 2,554 | 1,754 |
| `wlc HI` | 1,130 | 363 |
| `wlc C` | 565 | 29 |
| RF `AGC` table | 512 | 155 |
| glyphs | 225 | 167 |
| sum | 27,579 | 8,847 |

## Whole-image codecs on the default dry image (98,464 B)

| Codec | Bytes |
|---|---:|
| zlib -9 | 60,839 |
| Upkr -9, 1 parity context | 54,704 |
| **Upkr -9 -p 2 (what MB uses)** | **54,213** (54,052 with the call filter) |
| LZMA1 (lc2 lp1 pb1, 128 KiB dictionary) | 53,595 |

## Risks to check on a device (none done)

1. The copy and jump to code written to RAM: the same pattern as MB's installer SFX and stage 0, but unproven on this chip for `0x01C60000`.
2. Stack use: the stub runs on MB's stack and pushes about 100 B at its deepest (frames in `jump.S` and the C functions, by the disassembly); the app moves to its own stack afterwards.
3. `r1` reaches the app unchanged (`launched` entry), `r0` is the clock or the ROM pointer. The stub does not use either.
4. Every flasher change is a new pin; MB's code is unchanged but its boot image is rebuilt.
