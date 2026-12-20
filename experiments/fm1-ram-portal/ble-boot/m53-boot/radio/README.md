# M53 radio evidence and results

**BLOCK target radio.** The [M53 B study](../../../docs/development/independent-boot-plan.md)
checks synthetic ordering and interval constraints only. No boot inputs, target
size, radio ABI, received bytes or hardware observations.

Run from `experiments/fm1-ram-portal` with Python 3.9.6, standard library only.

```sh
python3 -B -m unittest discover -s ble-boot/m53-boot/radio -v
```

**First-round host result.** 8 tests passed. The 42-event example accepts RX then TX
and ordered shutdown. All 43 reset insertion points invalidate the session,
and deleting any single event fails. Separate traces exercise reuse, a late
masked completion, nested service, stuck transfers, missing waits, watchdog
expiry, deadlines and reserved spans. A Block ends the trace immediately.
Never release a quarantined buffer on that result. Physical rescue after
interruption remains unverified.

## Previous measurements

Snapshots under this experiment's docs/research, read with git show.
M50 (046a30d, m50-profile and m50-receiver) retained RF services in partial
echo links and measured 5,031 packed bytes for boot with inherited stage 0.
M51 (6199d0e, jieli-rf) measured 19,701 packed bytes with PLL substitution.
M52 (5c43cfb, ram-layout) measured 19,707 packed bytes for bare relocation.
None measures this model. [M47](../../../docs/research/rf-minimization.md)
compared 3,454 operations with mocked helpers and 157 µs of explicit waits.

## Evidence ledger

Offsets are hexadecimal from 0x01C00000, ends exclusive. Each row remains
BLOCK pending the evidence in the last column.

| Constraint | Evidence and host rule | Required before target use |
|---|---|---|
| RAM | M52 BSS A800–B8C0 occupies updater A800–16800. Accept only disjoint positive spans inside 2000–9400. This fences both stacks, low RAM, updater, low DMA, both loaders, app, log and retained data. | Whole live map including boot, descriptors, scratch and measured stack peaks. |
| IRQ ownership | M52 Sleep3 vector formula 7FE00 + 4n puts RX 29 at 7FE74 and event 45 at 7FEB4 within 7FD80–80000. Reject first write even for save/restore. All 128 words also cover context and header. Enable and polling rejected. | Documented relocation or explicit ownership through interruption and reset. Polling separately needs worst-case service timing. |
| IRQ service | [SPEC §3](../../../wifi/m-apps/m-bootloader/docs/SPEC.md) leaves entry IRQ state open. Abstract callbacks serialize and retain the slot through return. | Prove masks, source mapping, pending clears, priority, latency and nesting stack bounds. |
| PLL and calibration | M51 VCO failure handling differs. Require lock, live VCO result before bank write and live trim before group 8, bank and RX DC LUT patches, attenuation reset and BT compensation. Missing or late results abort. | Per-unit fields and readbacks, bounded failure branches, actual PLL and analog settling. |
| Timed writes | M47 groups 2, 3 and 8 supply 28, 62, 37 and 30 µs waits. Group 5 masked burst, group 6 live read and group 10 readback are milestones. | Verify every write and replay, burst spacing, A00 bit 14, 18 reads and six RMW marks. Milestones cannot establish trace parity. |
| Timer and watchdog | M52 polls TIMER4. One claim through restore, finite deadlines even while feeding, watchdog off before final sync per [v3.1 contract](../../../../../docs/development/tidepool-wifi-loader.md). | Establish exclusive timer, frequency, wrap, independent stuck-clock escape, service budget and reset fallback. |
| DMA | M52 bb A830–AE14 used four-byte alignment and two slots each way. Model checks address alignment, positive bounded count and exclusive ownership from submit through service or masked drain. | Prove reachable banks, descriptor and length constraints, coherency, completion ordering and idle indication. |
| Shutdown | Stop input and scheduling, mask with no handler or queued service, drain late DMA, stop RF, clear pending state, restore resources, release timer and synchronize. | Verify no late writes or retriggers, peripheral restoration, reset isolation and independent rescue at every boundary. |

## Model assumptions

The test map reserves 2000–8000 for imaginary boot data and two adjacent
64-byte slots. Each synthetic tick is one µs. The 100-tick step, DMA and
service limits and 500-tick watchdog and shutdown limits are arbitrary fault
injection thresholds. The finite event list supplies time and completion
facts. RX and TX use distinct mock service labels. A masked drain consumes
one completed slot without entering a handler. No synthetic success grants
permission to install vectors, start RF or hand off.

## Round 2 · WL82 constraints

**14 host tests passed** with the command above, including six new tests in
test_bounds.py. All target gates remain **BLOCK**. The measurements here
are test outcomes only. No radio link, execution or aggregate size result.

Sources below use the local M45 comparison snapshot under base/. Identify
bt/ble/ble_hw_wl82.c by SHA-256 prefix 87780991261f451b, bsp/chip/fm1_ble.h
by c42baac8be9754aa and fm1_irq.h by 604ab4ff6e46b852. HW denotes
docs/bt/BLE-HW-FACTS.md in that snapshot. The snapshot stays private.
These are driver observations and reverse engineering, with confidence
levels in HW. No implementation or tables imported.

### Ownership and routing · BLOCK

fm1_ble.h:254–257 and fm1_irq.h:29,95–122 show direct table stores.
ICFG controls enable and priority. It supplies no alternate handler address
in this code. The [M46 WL82 SDK snapshot](../../../docs/research/rom-wireless.md)
sdk_ld_sfc.c:23–24 and sdk_ld_sdram.c:19–20 place UPDATA_BEG at 7FD80
and exclude the top 512 bytes from general RAM. Neither layout nor
driver/cpu/wl82/system.ld supplies a boot vector relocation contract.
[SPEC](../../../wifi/m-apps/m-bootloader/docs/SPEC.md) lines 55, 245
and 1094 leave routing and entry state unknown and require reset for an
interrupt-using app. No documented ROM delegation found in these inputs.
Keep both words fenced even across reset. A working app IRQ path gives
no permission to repurpose retained bytes during boot.

### Polling and timing · BLOCK

HW §§2.1, 7–8 and fm1_ble.h:139–151 suggest a candidate with CPU IRQs
masked throughout, peripheral enables set and link 0 pending sampled at
0x28030 against 0x28028. RX bit 8 and event bit 0 have separate W1C
acks at 0x2802C. Service outstanding RX before event accounting, then
check group 2 and the status flag. Connection TX service follows RX.
The first-round event_irq label for synthetic TX has no hardware meaning.
Advertising RX can leave both control flags clear. Check the buffer
behind RXTOG (ble_hw_wl82.c:27–36,805–807,1199). Require bounded stable
snapshots and abort on ambiguity. Missing evidence includes pending
latching under CPU masking, ACK races, coalescence and slot overwrite time.

ble_hw_wl82.c:20–31 gives the earliest first window at 1,250 µs and
minimum interval at 7,500 µs. bounds.slack requires detection latency,
longest poll gap, competing work, service, commit latency and guard to
sum strictly below the respective deadline. With synthetic other costs
of 100 µs the last accepted gaps are 1,149 and 7,399 µs. These are
necessary checks only. Neither bounds the actual RX reuse interval.
HW §12 U5/U8 leaves timing and ISR maxima open even though the stored
trim IRQ driver met the first window on a unit. Need worst-case bounds
including MMIO stalls, TIMER4 ownership/rate, watchdog and protocol work.

### DMA layout · arithmetic passes, reachability BLOCK

Using [A's measured end](../boot/README.md) and HW §§3–4, bounds.window
checks a hypothetical contiguous [3060,3644) with instance 8040, control
at +40 and payload offsets 198, 2B4, 3D0, 4E4 including 20-byte headers.
Last possible aligned start 8E1C. This only checks 1,508 bytes against
the existing 4,192 live bytes and fences. New code and all other data
would need a fresh map. fm1_ble.h:189–195 sets SRAM base/end at 0x2FC84
and 0x2FCBC. Relative u16 fields constrain offsets alone. SPEC line 1088
discusses Wi-Fi, leaving BLE bank decode, cache ordering, write extent
and completion visibility at this candidate address unverified.

### Calibration · BLOCK

fm1_ble_rf.h:64–68,158–169,268–306 describes inferred VCO delays and
counts BBP timeout while still returning data. bounds.vco_trace rejects
timeout, contradictory flags, missed waits and exhausted search. At most
seven binary-search samples over 64 bands means up to 378 µs of scheduled
minimum waits alone (2 + 2 + 50 per sample). No elapsed-time bound.
docs/bt/RF-CALIBRATION.md:224 identifies a separate unbounded SDK wait.
Require independent deadlines and fatal propagation throughout, verified
lock, per-unit trim and settling evidence (HW §12 U2/U13/U14/U17).

### Abort and shutdown · BLOCK

fm1_ble.h:111–127 stops column 14, disables link sources, acknowledges
before and after waiting for 0x28038 bit 1 to clear. ble_hw_wl82.c:180–210
uses path-specific limits including 3 ms for connection stop. This does
not establish DMA idle or complete RF power-down. After abstract stop
and mask, bounds.abort demands independent DMA idle, then a clean second
sample after assumed clear and sync including both pending groups and
status bit 7. Reset, late activity, modular deadline or exhausted read
count invalidates the trace. Even a clean trace discards the transfer.
No independent DMA fence, proof against later writes, analog shutdown
sequence or reset isolation found. Keep buffers quarantined and refuse
handoff. The poll cap assumes CPU progress and returning reads.
