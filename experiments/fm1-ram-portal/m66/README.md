# M66 joint image size

The [M61](../m61/README.md) full-lto baseline reproduced at **17,841 B**
for a **16,112 B** slot after the outer wrapper. Offline models only.
Keep the FM-1 off. Never load these outputs or execute received bytes.

## Joint links

Bytes, smallest complete packed image first. The RF object includes
calibration and the reconstructed group 10 RAPP loop. The full link also
retains M53 boot, synthetic PLAY dispatch, M57 staging, shutdown and
the SPI, polling and DMA roots. Standalone RF sizes do not count here.

| Link | Raw | BSS | Stream | Packed | Over slot | Private RAM needed | RAM shortfall |
|---|---:|---:|---:|---:|---:|---:|---:|
| [M61 full-lto](../m61/link/README.md) | 20,288 | 1,656 | 17,417 | 17,841 | 1,729 | 39,625 | 9,929 |
| M61 full-mock | 20,572 | 1,656 | 17,631 | 18,055 | 1,943 | 40,123 | 10,427 |

M61 charges 160 B for startup, identity and padding, 44 B for the wrapper,
216 B for the decoder and 4 B for its result. The stream includes its
6 B header. Disjoint expansion needs at least packed + raw − 160 + BSS
in 29,696 B. The 90,112 B staging buffer stays reserved. In-place output
would overwrite live input and decoder code. Actual peak RAM is unknown.
The mock frame sum of 2,096 B and prefix sum of 44 B do not bound LTO,
interrupts or external callbacks.

## Reproduce the baseline

From the experiment root with the [M61 inputs](../m61/link/README.md)
(Sleep3 base, PI32v2 LLVM 23.1.8-1 bin directory and M48 archive), run

```sh
python3 -B m61/rf/check.py "$base" "$TOOLCHAIN" "$archive"
# Set d to the directory of m61_rf.o printed on the last line.
python3 -B m61/link/joint.py "$TOOLCHAIN" m53/staging "$d" --rf-object "$d/m61_rf.o"
```

The host rerun matched 2,704,248 ordered RF requests across twelve cases.
It passed byte-for-byte expansion, every truncation, invalid lengths,
header, CRC, literal and distance checks, plus PLAY shutdown and terminal
rejection. The [RF reference](../m61/rf/README.md) shares the synthetic
plant and SDK data. V15 ordering, a real BLE link layer, physical I/O,
IRQ ownership, DMA visibility and safe shutdown remain unverified.
