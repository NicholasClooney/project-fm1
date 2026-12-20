# Isolated RF event and APP1 study

**Partial RF probe measured offline at 2,678 B raw on PI32v2.**
Independent sizing uses injected bus replies. IRQ ownership and worst-case
timing gate [integration](../../../docs/development/independent-boot-plan.md) only.
No actual MMIO, vector operations, boot or LL objects. Do not load these ELFs.

Run from this experiment with M50 PI32v2 LLVM 23.1.8-1 (580601ce),
host clang and Python 3. Each run creates a fresh scratch/m53/rf-study/run.*
with dependencies, stack reports, maps, ELF, disassembly and flat bytes.

```sh
TOOLCHAIN=/absolute/path/to/llvm/bin sh ble-boot/m53-boot/rf-study/test.sh
```

## Register-level probe

Each row links one original bus.c variant at 2000, then independently at
3000 for compression (hex offsets from 01C00000, r3 -Oz without jump
tables). No inherited RF implementation, constants table or runtime library.
The three rows overlap. Use the last row for the measured subset.

| Commands kept | Raw | Stream incl. header | With decoder | Pad before BSS | BSS | Raw static RAM |
|---|---:|---:|---:|---:|---:|---:|
| 0,5 calibration and patches | 1386 | 1308 | 1524 | 2 | 104 | 1492 |
| 1–4 baseband and service | 1280 | 1218 | 1434 | 0 | 2500 | 3780 |
| 0–5 RF probe | 2678 | 2535 | 2751 | 2 | 2588 | 5268 |

Keep raw. Each stream starts immediately after the 216-byte decoder at
20D8. The largest packed case occupies [2000,2ABF) and [3000,4494)
including expansion and BSS, 8,019 live bytes plus a 1,345-byte gap.
The RF probe has 2,672 text, six filter constants bytes and no writable
initialized data. BSS includes the 972-byte generated channel table,
1,508-byte aligned pool, 48 bank limits, 32 DC input bytes, eight LUT
input bytes, one TX ownership byte, three padding and 16 fake bus bytes.
Stack reports for probe → sample → restart → field → get give
72 + 4 + 24 + 16 + 0 = 116 synchronous bytes. Exclude caller buffers
(up to 255 B RX or 251 TX), IRQ frames, external fixture and startup.

### Evidence and limits

Sources are the M45 comparison snapshot identified in the
[radio ledger](../radio/README.md), docs/bt/RF-CALIBRATION.md (RC,
SHA-256 prefix 9c162ead523d5916) and BLE-HW-FACTS.md (HW,
c5f557c4d290c28d). All commands use a volatile RAM mailbox. The host
test adds a register simulator to that mailbox. Only message generation
and reply handling count on target. Waits record microseconds without
sleeping. Each command is an independent cost probe, with the harness
responsible for order and discarding state on failure.

- RC §§2, 3.2, 3.5 and 4.1b supply PHY reset, detector pulses, midpoint
  search and 47 sweeps through codes 73–171, 24 MHz crystal PLL settings
  for 2442 MHz and three filter engine runs. Reject absent or too-low
  midpoint and cap busy polls at 32. The 110 µs restart and 80 µs pulse
  are requested delays. No proven lock criterion or real timer.
- RC §§4.1, 5–6 and HW §16.3 supply D-window access, signed ten-bit
  reconstruction, BT gain, phase and DC conversion and individual bank
  and RX DC patches. BBP reads add bounded ready checks. D values and
  DC pairs are injected. RC §§4.2–4.6 describe further measurement
  algorithms, omitted here including estimator setup, LO, IQ and DC
  searches. No independent full PHY window load, AGC words or RF-die
  base LUT derived from these contracts. The captured and SDK tables
  stay excluded. No crystal/PA policy, analog power sequence, SPI LUT
  upload, temperature tracking or complete timed write replay priced.
- HW §§2–5 and 8 supply channel generation, engine timing, column
  reset, pool offsets, RX-before-event acknowledgment, group-two timeout,
  global flag, advertising RX behind RXTOG, connection RX ownership and
  TX empty-bit service preserving SN. Event alone never frees TX.
  Synthetic table and pool identifiers are unrelated to linked addresses.
  One frame per call, stable snapshots required, simultaneous full RX
  slots refused. Stop uses the [ledger](../radio/README.md) column 14
  and busy check. No interrupt prologue, real DMA barrier, independent
  idle indication or analog power-off contract. No link start, advertising
  schedule, connection parameters, retransmission policy or ATT included.

Host UBSan/bounds checks cover deterministic comparator and D readback,
restart totals, filter results, LUT boundaries, stuck BBP, missing midpoint,
filter timeout, slot exhaustion, header preservation, RX errors, dual pending
order, late group flags and stuck stop. These checks establish neither
hardware equivalence nor a full RF size.

## Earlier event reducer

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

### Event reducer coverage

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

Separate [M47 comparison](../../../docs/research/rf-minimization.md) only.
28,904 raw / 19,703 packed covered a whole inherited bare GATT link with
stage 0. Its 4,491-byte program cannot be credited to this reducer.

## Host-only APP1 and shutdown

Five unittest cases pass. stage.py uses the [§11.8 trailer](../../../wifi/m-apps/m-bootloader/docs/SPEC.md)
and [v3.1 policy comparison](../../../../../docs/development/tidepool-wifi-loader.md).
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
