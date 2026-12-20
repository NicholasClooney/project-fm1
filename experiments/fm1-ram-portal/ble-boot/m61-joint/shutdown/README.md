# M61 offline shutdown gate

Hardware handoff stays blocked. This model can reach only M57's one-shot
spy. It has no transfer of control, peripheral access or startup code.

## Evidence

Sleep3 bsp/chip/fm1_rf_cal.h:161–176 (SHA-256 prefix 06a2507034ffa993,
pinned by ble-boot/m59-rf/study.py) defines mode 5 as synthesizer only. All six
enable predicates are false and the loop applies the table. Values above
5 select RX. There is no independent synthesizer-off check in that path.
ble-boot/m59-rf/radio.c:206–209 requests mode 5 and QUIET. Its success cannot
supply M61_SYNTH_OFF. fm1_ble.h:103–127 describes a bounded link stop
and interrupt cleanup. Neither establishes analog power loss or excludes
later bus activity. No verified power-down sequence was found here.

## Joint link and host test

Use an unmodified experiment directory from 6bc68c7 as M57. Run here
from the M61 experiment directory with host clang.

    sh ble-boot/m61-joint/shutdown/test.sh "$M57"

Compile shutdown.c with -I"$M57" in place of stage.c, link M57 protocol
probe, link and freestanding runtime as usual, retain run and m61_shutdown.
Keep the M57 payload section separate. The host test includes the M57
check harness to reuse its full packet loader and rejection assertions.
It uses synthetic data only, with UBSan and bounds checks.

Use run for reception through the final peer ACK. Route **all** subsequent
events through m61_shutdown(session, tick, op, evidence, hazards).
Direct run remains a separate sizing entry and bypasses this extra gate.
One session per simulated boot. True means the supplied step succeeded.
Use the same nonzero epoch and monotonic elapsed ticks from shutdown start
below 500. The caller must deliver faults and deadline events even when
no progress occurs. No autonomous clock or asynchronous monitor exists.

Each step needs CONFIRMED for that operation and CONTINUOUS for lossless
observation since the previous checkpoint. Accumulate positive evidence
through SPY, rechecking it each time. Any hazard, including reset, a late
DMA beat, IRQ or coverage gap, closes the receiver permanently for this
session. Unknown evidence must be left clear.

| M57 op | Additional requirement |
|---|---|
| 7–9 STOP_INPUT, STOP_SCHEDULE, MASK | Ordered confirmations |
| 10 HANDLERS_IDLE | Both cores quiescent |
| 11 DMA_IDLE | Independent bus idle |
| 12 RF_OFF | Radio quiet and separately witnessed synthesizer off |
| 13 CLEAR_PENDING | Both pending groups and status clear after sync |
| 14 RESTORE | Later sample after an independently bounded drain interval |
| 15–17 RELEASE_TIMER, WATCHDOG_OFF, LSB60 | Confirm each transition |
| 18–20 VALIDATE, SYNC, SPY | M57 checks APP1, CRC and pinned digest before and after sync |

DRAIN_BOUND asserts the whole interval was covered as in fbeee5d
ble-boot/m53-boot/irq-study/observations.md. The model only enforces positive tick
separation. Neither a real bound nor independent observations are
available. All-positive input is a counterfactual test. A reset event
models invalidation only. RAM erasure, reset persistence, clock and
watchdog control, ownership, vector changes, cache maintenance, execution
safety and absence of activity beyond the finite trace remain unproven.
No updater window, flash, reserved vectors or physical teardown are used.
