# M53 radio evidence and results

**BLOCK target radio.** The [M53 B study](../../docs/development/m53-boot.md)
checks synthetic ordering and interval constraints only. No boot inputs, target
size, radio ABI, received bytes or hardware observations.

Run from `experiments/fm1-ram-portal` with Python 3.9.6, standard library only.

```sh
python3 -B -m unittest discover -s m53/radio -v
```

**Host result.** 8 tests passed. The 42-event example accepts RX then TX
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
None measures this model. [M47](../../docs/research/rf-minimization.md)
compared 3,454 operations with mocked helpers and 157 µs of explicit waits.

## Evidence ledger

Offsets are hexadecimal from 0x01C00000, ends exclusive. Each row remains
BLOCK pending the evidence in the last column.

| Constraint | Evidence and host rule | Required before target use |
|---|---|---|
| RAM | M52 BSS A800–B8C0 occupies updater A800–16800. Accept only disjoint positive spans inside 2000–9400. This fences both stacks, low RAM, updater, low DMA, both loaders, app, log and retained data. | Whole live map including boot, descriptors, scratch and measured stack peaks. |
| IRQ ownership | M52 Sleep3 vector formula 7FE00 + 4n puts RX 29 at 7FE74 and event 45 at 7FEB4 within 7FD80–80000. Reject first write even for save/restore. All 128 words also cover context and header. Enable and polling rejected. | Documented relocation or explicit ownership through interruption and reset. Polling separately needs worst-case service timing. |
| IRQ service | [SPEC §3](../../rust-poc/backup/m-bootloader/docs/SPEC.md) leaves entry IRQ state open. Abstract callbacks serialize and retain the slot through return. | Prove masks, source mapping, pending clears, priority, latency and nesting stack bounds. |
| PLL and calibration | M51 VCO failure handling differs. Require lock, live VCO result before bank write and live trim before group 8, bank and RX DC LUT patches, attenuation reset and BT compensation. Missing or late results abort. | Per-unit fields and readbacks, bounded failure branches, actual PLL and analog settling. |
| Timed writes | M47 groups 2, 3 and 8 supply 28, 62, 37 and 30 µs waits. Group 5 masked burst, group 6 live read and group 10 readback are milestones. | Verify every write and replay, burst spacing, A00 bit 14, 18 reads and six RMW marks. Milestones cannot establish trace parity. |
| Timer and watchdog | M52 polls TIMER4. One claim through restore, finite deadlines even while feeding, watchdog off before final sync per [v3.1 contract](../../../../docs/development/tidepool-wifi-loader.md). | Establish exclusive timer, frequency, wrap, independent stuck-clock escape, service budget and reset fallback. |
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
