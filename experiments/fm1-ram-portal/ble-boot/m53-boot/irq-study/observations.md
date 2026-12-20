# M58 offline observation protocol

**Hardware BLOCK.** Compare three reset captures and two independent bounded
experiments using metadata only. No device collector exists here. Exit zero
means the supplied observations satisfy this narrow profile. All buffers
remain quarantined. PLAY stays unavailable.

From the experiment directory, reproduce the synthetic example and fault tests.

```sh
mkdir -p scratch
python3 -B ble-boot/m53-boot/irq-study/test_trace.py > scratch/m58.json
python3 -B ble-boot/m53-boot/irq-study/check_trace.py < scratch/m58.json
python3 -B -m unittest discover -s ble-boot/m53-boot/irq-study
python3 -B -m unittest discover -s ble-boot/m53-boot/radio
```

Expected peak 6 µs, cold changed/changed, software and watchdog same/same,
ownership UNKNOWN. Invalid or incomplete input exits nonzero. Keep the JSON
in ignored scratch. Values below are unsigned 32-bit integers, times in
unwrapped µs on a common clock per experiment, ties in witness order.
Addresses are offsets from 0x01C00000. Example timings, handler classes and
thresholds are invented. Keep board/mask revision, build ID, reset cause,
observer coverage, resolution, uncertainty and dropped-record count alongside
each capture. Reject gaps, ambiguous ordering and mixed builds before import.
Never include payloads, private RAM or actual handler addresses.

## First step and reset comparison

First obtain the matching ROM contract and verify a passive, non-mutating
observer can distinguish both cores, reset cause, vector fetch and guard
state before the first instruction. Without that capability stop here.
Under separate approval start with **one ordinary cold start**, already
running app through next entry and first mask only. Keep this partial trace
incomplete. Do not install probes in vectors or induce faults. Expand only
after review to normal handoff and separately authorized reset cases.
[Recovery prerequisites](README.md#before-any-future-boot-write) still apply.

For each of resets.cold, software and watchdog, capture pre (quiet attached
app before reset), entry (ROM to boot), rti (continuation before mask),
mask (immediately after), handoff (before app), init (default table installed)
and attached (both BLE handlers attached and guard restored). Each row is
[slot29, slot45, protected, enabled, pending, core0Dispatch, core1Dispatch].
Use stable comparison IDs per distinct word across the run, 1 default,
2 known RX, 3 known event, 0 a known zero, other values distinct. Omit
unknowns and reject the run. Enabled and pending use packed RX/event bits
0/1 aggregated across cores. Count any dispatch since prior sample.
Require quiet boundaries, no boot enable or drift, and the expected app
transition. “same” compares endpoints only. It cannot determine retention
versus reconstruction or permission to borrow either slot.

Local M46 Tuya 308788ad cpu/wl82/sdk_ld_sfc.c:23–39 excludes the table
from ram0. M45 fm1-base bsp/chip/fm1_irq.h:95–122 initializes defaults,
fm1_ble.h:254–258 attaches 45 then 29, device/radio.c:110–112 brackets
attachment with protection changes. See [source inventory](README.md).
None defines a boot lease or establishes pre-mask routing.

## Masked polling

In a separately reviewed isolated setup require independent timestamped
source edges and a final external edge count (total). Attribute only link
zero with CPU delivery masked throughout. Merge poll rows
[time, op, IRQ, sequence, bits]. Number edges from 1 in witness order.
For each edge (0, bits zero) require visibility (1, enabled AND pending),
ACK (2, exact observed W1C mask) and effective service (3, bits zero)
in order. RX uses 256 and event uses 1. Each visible bit requires its own
preceding independent edge in witness order. Both may appear together.
Conservatively reject a bit still visible after its ACK, even before service.
Finish RX before event accounting.
Repeat with simultaneous edges, a second edge around ACK, watchdog work
and bus contention. Same-source overlap is conservatively unresolved even
if later serviced. Require peak strictly below budget, predeclared as the
smaller of response deadline and independently observed earliest reuse
minus timing uncertainty and guard. Unknown bound blocks interpretation.

M45 fm1_ble.h (SHA-256 prefix c42baac8be9754aa):139–162 supplies masks,
second group and status. ble_hw_wl82.c:805–807,1130–1178 motivates tracking
RXTOG independently of CNTL and distinguishing ACK from actual service.
Do not infer source count from polling or use clear CNTL as evidence of loss.

## DMA and shutdown

Use a separate isolated witness for bus direction, decoded destination,
visibility and idle. No radio traffic or executable input is needed by this
checker. Record dma.window [base, exclusive end, instance], slots keyed by
rx0/rx1/tx0/tx1 with [relative payload offset, capacity], and live as every
additional [start, size] beyond [A and the one-link map](../radio/README.md#dma-layout--arithmetic-passes-reachability-block).
Use only with that build layout. M45 fm1_ble.h:189–195 supplies base/end,
not the bank decode. Compare independent bank observations against the map.

For each slot in that order, runs contains times [submit, completion signal,
verified visibility, earliest reuse boundary, pattern match, guards intact]
and bus rows [time, address, bytes, write]. Require contiguous full payload
coverage in an isolated synthetic pattern trial, RX writes and TX reads.
Compare expected pattern at the consumer and check both adjacent guards
through the tail. Retain **every** payload beat including late ones, even
after shutdown. Reject aliases, unrelated writes, partial or ambiguous
transfers. A full-capacity test is a coverage hypothesis, not a legal PDU
size or a request to drive the controller.

M45 fm1_ble.h:111–127 checks busy and acknowledges twice. Independently
observe shutdown [input and scheduling stopped and masked, idle, clear and
sync complete, recheck, end of watch]. At idle, recheck and end record
states [busy, primary pending, secondary pending, status flag, independent
DMA idle, unexpected activity since prior checkpoint]. Require quiet samples
and a continuous watch through tail within stop_limit from stop. Predeclare
watch duration from a documented drain bound. Without one a clean tail is
only a finite observation.

Stop on any contradiction, reset during polling or DMA, observer overflow,
unknown owner, timeout, retrigger or late access. Discard and quarantine,
never hand off. The simulator cannot validate witness independence, actual
bus reachability, cache coherence, worst-case timing, reset isolation,
RF shutdown or absence of future writes. No hardware evidence was collected.
