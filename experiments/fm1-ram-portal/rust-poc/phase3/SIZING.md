# Full Wi-Fi Recovery sizing

The PI32v2 sizing probe linked at revision `9711521`. Its raw LZMA1 stream takes **13 × 4 KiB** after rounding, one block more than the matched Backup 02 build. Both links passed the section and page checks, the overlay retained the probe symbols, and both streams round-tripped on the host. These are build measurements only. Phase 05 still needs a budget for a runnable Recovery image.

| Bytes | Backup 02 | Phase 03 overlay | Overlay − Backup |
| --- | ---: | ---: | ---: |
| ELF .text | 77,832 | 89,732 | +11,900 |
| ELF .bss | 165,304 | 165,300 | −4 |
| ELF .stacks | 17,408 | 17,408 | 0 |
| ELF .dma | 3,328 | 3,328 | 0 |
| Slot free | 63,040 | 51,144 | −11,896 |
| Low free | 35,584 | 35,584 | 0 |
| APP1 | 77,840 | 89,740 | +11,900 |
| APP1 rounded to 4 KiB | 81,920 | 90,112 | +8,192 |
| Raw LZMA1 | 47,752 | 51,247 | +3,495 |
| Raw LZMA1 rounded to 4 KiB | 49,152 | 53,248 | +4,096 |

The [M35 handoff](../../docs/development/handoff-2026-12-20.md) recorded 47,525 B compressed for Backup 02. Use the paired 47,752 B baseline above for every compression delta.

## Reproduce offline

Run from the experiment root. The verified run used the SHA256-checked [upstream releases](../backup/README.md) LLVM `pi32v2-23.1.8-1` (including llvm-readelf) and Rust `pi32v2-1.100.1-1`, plus system Cargo 1.90. The Rust kit supplies rustc, sources and vendored dependencies. Cargo comes from the host. The Makefile sets `RUSTC_BOOTSTRAP=1` and defaults to `CARGO ?= cargo`. Cargo building `kit/sysroot` misses the compiler source tree’s vendor configuration and can fail offline on `cfg-if`. Point a fresh, isolated Cargo home at the absolute vendor directory. Leave global settings, sources, lockfiles and build scripts unchanged.

```sh
python3 rust-poc/phase3/size.py --check
(
  set -eu
  export TOOLCHAIN=/absolute/path/to/pi32v2-llvm
  export PI32V2_RUST=/absolute/path/to/pi32v2-rust
  mkdir -p scratch
  CARGO_HOME=$(mktemp -d "$PWD/scratch/sizing-cargo.XXXXXX")
  export CARGO_HOME
  cat > "$CARGO_HOME/config.toml" <<EOF
[source.crates-io]
replace-with = "vendored-sources"
[source.vendored-sources]
directory = "$PI32V2_RUST/lib/rustlib/src/rust/library/vendor"
[net]
offline = true
EOF
  python3 rust-poc/phase3/size.py
)
```

The check dry-runs make, tests synthetic ELF bounds and compression, and type-checks the shared no_std modules on the host. Only the run without `--check` measures target builds. It stages committed Backup sources twice under temporary scratch, without patch replay. Each root uses `make build/fm1/wifi.app`, Cargo offline, RUST_OPT=z, one codegen unit, fat linker-plugin LTO, inline threshold 50, lld O3, relaxation and section GC. The script prints tool versions and allocated sections, checks APP1 (.text plus 8-byte trailer), and round-trips raw LZMA1 over the whole file (9 extreme, 1 MiB dictionary, lc/lp/pb 1/1/1). Each rounded size is ceil(bytes/4096) × 4096.

Both builds use the existing Wi-Fi/TCP loop, QR and read-only Backup page. The overlay adds an opaque dispatch from TCP peek to the shared upload session, its page and the install engine. Inert read, erase and program always fail behind optimization barriers. Check both page byte strings in APP1 and the upload, session and three media symbols in the linked ELF. Missing paths or failed links invalidate the comparison. These checks cannot prove runtime behavior. The probe omits production TCP routing, response delivery, disconnect handling and real media. Never launch either image.

## RAM accounting

The [linker script](../backup/kit/app.ld.S) defines two separate regions.

- Slot [0x01C30000, 0x01C7F000) has 323,584 B. Subtract the highest allocated end relative to origin, including alignment, .text (also initialized data), .bss and .stacks (16,384 main + 1,024 exception). Actual stack high water is unknown.
- Low [0x01C16800, 0x01C20000) has 38,912 B separately for NOLOAD radio DMA. Its slack cannot extend the slot.
- TCP rings total 24,576 B (two × (8,192 RX + 4,096 TX)). Both builds share one 3,072 B scratch. The overlay adds one static session including a 4,096 B sector, 1,024 B sector CRCs, 144 B metadata and parser fields. The linked `PROBE_SESSION` occupies 5,296 B including all fields. The .bss delta covers the entire section. These globals already count in .text or .bss. Never add them again. No image-sized receiver buffer.

Real media drivers, trust checks, boot discovery, decompressor and workspace have no measured allowance. The compressor dictionary is a host setting. No loader, persistence, survival or firmware compatibility follows from this test.
