# M61 offline radio I/O

Hardware remains blocked. Link io.c with a study and include io.h.
No startup, peripheral access, vector changes or executable input.
Run from the experiment directory with host clang and Python 3.

```sh
sh ble-boot/m61-joint/io/test.sh
python3 -B -m unittest discover -s ble-boot/m53-boot/irq-study
python3 -B -m unittest discover -s ble-boot/m53-boot/radio
```

The native UBSan/bounds harness checks 512 synthetic keys, 28 individual
access failures, timeouts, budget edges and four DMA slots. The IRQ command
runs ownership and M58 observation tests in this tree. See the
[observation protocol](../../m53-boot/irq-study/observations.md) for capture
and rejection rules.

## RF die port

Sleep3 bsp/chip/fm1_ble_rf.h (SHA-256 pinned by
[study.py](../../m59-rf/study.py)) lines 53–55, 65, 185–198 and 400–403
supply register keys, busy test, kick and pair order. This is application
source evidence, not a silicon specification. M59 upload sends op 3 with
key index*256+command (14 then 13 for each index 0 through 255).
Pass key and value unchanged to m61_spi and use its return as reply.
The caller owns ordering and must abandon the epoch on failure. Initialize
M61IO with a synchronous mock access and context, failed zero. Return 1
per successful access, supplying a full unsigned word on reads. Keep
callbacks bounded and non-reentrant. All keys are integers in host memory.

Poll CTL 0x14028 bits 22–20, issuing zero to WAIT 0x14034 per busy
sample. Write DATA 0x1402C then CTL 0x10000 | key. Read and modify CTL
ten times, setting bit 4 five times then clearing it five times. Unlike
the reference timeout counter, fail permanently at 1000 busy samples
before DATA. Add an independent identical post-check even for the last
word. Failure after DATA leaves uncertain state with no undo.
Idle path costs 24 callbacks per word or 12,288 per upload. Last
successful poll on both sides costs 4,020 per word. These are counts,
not elapsed bounds. Clear busy alone cannot prove acceptance or settling.
No command 6 readback, LOCK, QUIET, BBP, trim or real M59 integration.

## Masked service and DMA

Keep both CPU deliveries masked. No boot lease for IRQ29/45 follows from
the app takeover in mission/m53-1 a1ce5420 ble-boot/m53-boot/irq-study/README.md.
m61_poll assumes M58 lossless attribution and RX before event. Supply
known unsigned worst-case µs only, zero for known absent costs only.
Require detection, gap, contention, both services, commit, uncertainty
and positive guard together strictly below min(response, earliest reuse).
With 30 µs outside the gap and synthetic reuse 80, even a 1250 response
allows only 49 µs. Reuse 2000 permits 1219. Unknown reuse blocks.
No timer, ACK, source counting or watchdog implementation.

m61_dma models one isolated M58 coverage trial. Initialize base and
exclusive live_end as offsets from 01C00000, slot 0–3 in RX0/RX1/TX0/TX1
order, remaining fields zero. Keep configuration fixed. Reserve through
live_end including all live allocations in [2000,9400) and require the
[one-link window](../../m53-boot/radio/README.md) entirely above them.
3060 is only the A floor. No joint placement assumed, no updater space.
Feed SUBMIT, contiguous BEATs (independently decoded RAM offset, byte
count, write flag), COMPLETE, VISIBLE, STOP and independent IDLE.
Use zero arguments except on beats. Any unexpected beat including after
idle permanently invalidates the trial. Keep watching and quarantine
even on success. No general scatter, descriptors, concurrent slots,
guard inspection, cache model or release. Never infer the M57 staging
DMA_IDLE confirmation (6bc68c7) from successful returns.

## Minimum missing evidence

Retain M58 prerequisites and separate approvals. First need a matching
port contract and passive timestamped evidence of DATA/CTL order, kick
side effects, busy assertion and final drain against an independent
acceptance witness. Bound access stalls under contention. Need both-core
mask coverage, independent edge-to-service maxima and earliest reuse.
For the actual joint map verify bank decode, visibility and guard integrity
each way through a documented drain bound with continuous late-write
coverage. Clean finite traces alone cannot authorize handoff.
