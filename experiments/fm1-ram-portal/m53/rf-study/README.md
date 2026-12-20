# Isolated RF event and APP1 study

**Real calibration, driver and IRQ size remain blocked.** The [plan](../../docs/development/m53-boot.md)
requires ownership and timing evidence before implementing a target driver.
The [radio ledger](../radio/README.md) still lacks it. Only an original
synthetic event reducer was compiled for PI32v2. Do not load these ELFs.

Run from this experiment with M50 PI32v2 LLVM 23.1.8-1 (580601ce),
host clang and Python 3. Each run creates a fresh scratch/m53/rf-study/run.*
with dependencies, stack reports, maps, ELF, disassembly and flat bytes.

```sh
TOOLCHAIN=/absolute/path/to/llvm/bin sh m53/rf-study/test.sh
```

## Measured costs

| Independent link or stream | Initialized bytes | Static RAM including padding |
|---|---:|---:|
| path.o at 2000, r3 -Oz without jump tables | 449 | 1976 |
| unpack.o at 2000 | 216 | 216 |
| path.o relinked at 3000 | 449 | 1976 |
| Encoded relink including six-byte header | 451 | 451 |

Offsets are hex from 01C00000. Raw has 436 text, 13 constants, three
alignment bytes before 1,524 BSS (1,508 four-byte aligned pool and 16
state including padding). No initialized writable data. Packed costs
**667** including decoder and zero stream alignment padding, 218 more
than raw. Reject packing. The hypothetical simultaneous spans are
[2000,229B) and [3000,37B8), 2,643 live bytes plus a 3,429-byte hole.
Stack reports give 16 bytes for step, 40 for unpack including its zero-frame
half helper. Excludes callers, injected packet (up to 264), startup, BSS
clear, synchronization, interrupts and reserved 5,120 stack bytes.
No combined link, executable wrapper or complete receiver budget.

measure.py checks dependencies, object inputs, allocated bytes against ELF,
disassembly calls and disjoint bounds. Only native host tests execute.
The original greedy encoder uses literals or copies of 1–128 bytes up to
256 bytes back. Header holds little-endian stream size including header,
expanded size and CRC16/XMODEM. Host UBSan/bounds checks exact decoded
bytes, overlapping copies, every truncation, bad size, CRC and distance.
Tool SHA-256 prefixes in clang, ld.lld, llvm-objcopy, llvm-objdump and
llvm-readelf order are 0a6455b3c7c8, 9078627dca7e, d245edd757e5,
5595e1cdce42 and 1e0f5633a1bc.

## What survives the link

step consumes external observations. The [radio model and bounds](../radio/)
supply group waits, VCO search, two slots each way and pending bits.
The LOCK through COMP phases check order, selected waits, a bounded
six-bit search, bank and mock trim echo. Other group events are markers.
SNAPSHOT takes two matching pending samples, synthetic slot bits 9–10,
copies RX before retiring TX and rejects busy reuse. EVENT as TX completion
is a fixture assumption. Shutdown consumes ordered confirmations. The
500 and 7500 tick gaps are synthetic filters, with no real-time guarantee.
Host checks exercise skipped phases, short waits, exhaustion, both slots,
unstable samples, reuse and shutdown. No LL scheduling, ACK, GATT or
reassembly is duplicated. No MMIO, captured table, actual PLL, analog
trim acquisition, DMA programming, IRQ entry or live polling is priced.

Separate [M47 comparison](../../docs/research/rf-minimization.md) only.
28,904 raw / 19,703 packed covered a whole inherited bare GATT link with
stage 0. Its 4,491-byte program cannot be credited to this reducer.

## Host-only APP1 and shutdown

Five unittest cases pass. stage.py uses the [§11.8 trailer](../../rust-poc/backup/m-bootloader/docs/SPEC.md)
and [v3.1 policy comparison](../../../../docs/development/tidepool-wifi-loader.md).
A trusted caller supplies a fresh epoch, one version label bound externally
to exact length and SHA-256, and three synthetic runtime spans. APP1 carries
no independent version field. Require disjoint aligned BSS, DMA and stack
inside [30000,7F000). No real app map or approved pin was supplied.
Ordered writes stage 16, 65537, 90112 and 131072 bytes, maximum end 50000.
The upstream LL must absorb retries. Here every fault invalidates the
session with zero retries and quarantines RAM. Tests inject six failures
at every shutdown step, reject bad ranges, offsets, trailers and stale
epochs, and replace validated bytes with another CRC-valid file.
Recheck digest and trailer at the byte-zero call spy after synthetic sync.
Only a tuple records the address and 60 MHz. Return means rescue.
Host hashlib, clock, ownership and idle assertions give no target credit
or proof against concurrent writes.

## Evidence needed before integration

1. Establish a documented route outside retained 7FE74/7FEB4 or prove
   masked pending latching, clear races, slot lifetime and worst-case
   latency including protocol work. Keep updater RAM fenced.
2. In a separately authorized lab run, verify independent recovery first.
   Measure PLL lock, every calibrated write and live per-unit readback,
   timeout and settling across units, temperature and supply variation.
3. Check DMA bank access, alignment, cache visibility, stack high water,
   timer and watchdog under load. Trace late transfers and pending IRQs
   through mask, idle, RF power-down, restore and reset at each transition.
   Require write exclusion through handoff and a reviewed runtime map and
   immutable policy before any real transfer. No hardware exercised here.
