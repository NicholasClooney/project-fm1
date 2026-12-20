# Full Wi-Fi Recovery sizing

**Unmeasured.** The integrated host check passed at A+B revision `e4dd39d`. Target sizing exited 1 before either link. The local PI32v2 LLVM and Rust directories were absent and neither toolchain variable was set. For Phase 05, leave the required storage and RAM budgets open. Historical Backup 02 LZMA (47,525 B) and host object sizes cannot establish Recovery fit.

| Target evidence (bytes) | Backup 02 | Phase 03 overlay | Delta |
| --- | --- | --- | --- |
| ELF .text / .bss / .stacks / .dma | unknown | unknown | unknown |
| Slot / low headroom | unknown | unknown | unknown |
| APP1 / rounded to 4 KiB | unknown | unknown | unknown |
| Raw LZMA1 / rounded to 4 KiB | unknown | unknown | unknown |

## Reproduce offline

Run from the experiment root. Host checks use Python 3.9.6 and rustc 1.90.0 here. The [upstream build notes](../backup/README.md) name LLVM pi32v2-23.1.8-1 and Rust pi32v2-1.100.1-1. These are prerequisites, not observed versions. Provide installed tools including llvm-readelf, compiler sources and a warm offline Cargo cache.

```sh
python3 rust-poc/phase3/size.py --check
TOOLCHAIN=/path/to/pi32v2-llvm PI32V2_RUST=/path/to/pi32v2-rust python3 rust-poc/phase3/size.py
```

The check dry-runs make, tests synthetic ELF bounds and compression, and type-checks the shared no_std modules on the host. Only the second command measures target builds. It stages committed Backup sources twice under temporary scratch, without patch replay. Each root uses `make build/fm1/wifi.app`, Cargo offline, RUST_OPT=z, one codegen unit, fat linker-plugin LTO, inline threshold 50, lld O3, relaxation and section GC. The script prints tool versions and allocated sections, checks APP1 (.text plus 8-byte trailer), and round-trips raw LZMA1 over the whole file (9 extreme, 1 MiB dictionary, lc/lp/pb 1/1/1). Each rounded size is ceil(bytes/4096) × 4096.

Both builds use the existing Wi-Fi/TCP loop, QR and read-only Backup page. The overlay adds an opaque dispatch from TCP peek to the shared upload session, its page and the install engine. Inert read, erase and program always fail behind optimization barriers. Check both page byte strings in APP1 and the upload, session and three media symbols in the linked ELF. Missing paths or failed links invalidate the comparison. These checks cannot prove runtime behavior. The probe omits production TCP routing, response delivery, disconnect handling and real media. Never launch either image.

## RAM accounting

[Linker script](../backup/kit/app.ld.S) limits and source reservations, pending measurement:

- Slot [0x01C30000, 0x01C7F000) has 323,584 B. Subtract the highest allocated end relative to origin, including alignment, .text (also initialized data), .bss and .stacks (16,384 main + 1,024 exception). Actual stack high water is unknown.
- Low [0x01C16800, 0x01C20000) has 38,912 B separately for NOLOAD radio DMA. Its slack cannot extend the slot.
- TCP rings total 24,576 B (two × (8,192 RX + 4,096 TX)). Both builds share one 3,072 B scratch. The overlay adds one static session including a 4,096 B sector, 1,024 B sector CRCs, 144 B metadata and parser fields. Use the linked PROBE_SESSION size for the entire object. These globals already count in .text or .bss. Never add them again. No image-sized receiver buffer.

Real media drivers, trust checks, boot discovery, decompressor and workspace have no measured allowance. The compressor dictionary is a host setting. No loader, persistence, survival or firmware compatibility follows from this test.
