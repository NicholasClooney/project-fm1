# BLE boot component budget

The smallest bidirectional path measured here costs **22,049 B packed**, still **5,937 B over flash and 5,192 B over private RAM** before receiving a trusted APP1. A red error strip adds 427 B packed. These are offline sizing links. Neither fits the stock boot layout.

## Where the 20,455 B went

Use [M44's A and B](boot-budget.md) with REC rescue, checked XIP boot and, for B, PLAY entry and the Sleep3 receiver at -Oz. B reproduces the stage 1 SHA-256 and 25,507 B total. A occupies 5,052 B. Each total includes stage 0 (2,516 B for all B variants), plus raw stage 1 or its filtered greedy Upkr stream with header. No BANKCB wrapper. All sizes below are bytes.

Each row starts from B. Saved is relative to B. RAM over is linked end minus 0x01C09300. Negative means room. The first eight cuts break required behavior. They measure dependency costs only.

| Probe | Cut | Raw | Packed | Saved | RAM over |
|---|---|---:|---:|---:|---:|
| base | none | 34552 | 25507 | 0 | 15648 |
| rf | RF initialization | 21204 | 17128 | 8379 | 1048 |
| cal | live trim before record 187 | 31384 | 23205 | 2302 | 12472 |
| irq | both radio IRQ bodies | 24488 | 17495 | 8012 | 3904 |
| ll | LL receive and event end | 28084 | 20336 | 5171 | 7600 |
| ctrl | LL control receive | 33424 | 24683 | 824 | 14520 |
| host | L2CAP receive and event | 29708 | 21606 | 3901 | 9224 |
| att | ATT receive and event | 30368 | 22159 | 3348 | 10152 |
| midi | MIDI input codec and outgoing events | 32524 | 23796 | 1711 | 12584 |
| irq-rf | both IRQs and RF init | 11136 | 9135 | 16372 | -10704 |
| sysex | bypass remote parser and frame sink | 34304 | 25308 | 199 | 14728 |
| log | silence shim_log | 33940 | 25005 | 502 | 15032 |
| small | ATT MTU 23, LL TX ring 64 | 34524 | 25420 | 87 | 14208 |

A way to reconcile the delta exactly is to difference successive linked totals along the call path. From B through midi, att, host, ll, irq, irq-rf and finally A the reductions are **1,711 + 1,637 + 553 + 1,270 + 2,841 + 8,360 + 4,083 = 20,455**. The last term includes startup, advertising setup, remaining application state, PLAY and stage 0 changes. These are differences between controls. Inlining, unreachable dependencies and compression move bytes between buckets. For example, removing RF alone saves 8,379. Calibration is inside that cost.

- ble_start (1,796 raw) attaches both vectors and starts the controller. RF/PHY includes ble_rf_prog (5,795), AGC (512), address and field tables (172 and 208), fm1_ble_rf_exec (2,098) and fm1_rfc_before_187 (1,618). Even the unusable RF stub alone misses flash by 1,016.
- RX IRQ (938) and event IRQ (1,754) share hw_rx_service (3,260). Advertising and CONNECT_IND lead into LL scheduling, control, data TX and acknowledgement. LL feeds L2CAP reassembly and signalling, then ATT discovery, CCCDs and writes. Much of this is inlined. Silencing TX loses connection support.
- MIDI input reaches own_in (512 RAM), ble_poll (852 code) and br (664 RAM) for SysEx. Output includes ble_out (416 RAM). Shrinking buffers alone takes bll from 1,316 to 356, bhs from 268 to 44 and batt from 280 to 56. Radio DMA and PLL storage remain. A smaller MTU requires smaller writes.

## Bidirectional probe

Replace both UUIDs in advertising and the database (low byte 0x45), keep discovery, subscribe on handle 15 and write without response to 14. Echo the bytes as a notification through ble_ll_send with TX room reserved for replies. Empty, unsubscribed and congested commands can be dropped. No MIDI framing, queue draining or SysEx assembly. This requires a custom central. It tests a data path only.

| Probe | Raw | Packed | Saved | Flash over 16112 | RAM over |
|---|---:|---:|---:|---:|---:|
| gatt | 31144 | 22741 | 2766 | 6629 | 9224 |
| gatt-log-small | 30656 | 22283 | 3224 | 6171 | 7328 |
| gatt-log-small-bare | 30348 | 22049 | 3458 | 5937 | 5192 |
| with-strip | 30948 | 22476 | 3031 | 6364 | 6200 |

Bare removes application crash logging and audio/input suspension and resumption, assuming no running application peripherals. It retains RF calibration, both IRQs, LL control, TX/RX and connection events. The strip is M44's one-second failure indication before ROM rescue, without SD probing.

Both stock-limit links fail. Stage 1 starts at 0x01C029D4. Stage 0 reserves 256 B at 0x01C09300, exception stack at 0x01C09400 and main stack at 0x01C09800 through 0x01C0A800 exclusive.

- Bare initialized end 0x01C0968C intrudes 652 B into the exception stack. BSS ends at 0x01C0A748, leaving just 184 B below unpack scratch and overwriting most of the main stack.
- Strip initialized end 0x01C098E4 reaches 228 B into the main stack. BSS ends at 0x01C0AB38, 824 B into scratch. BSS clears after unpack, so this overlap is phase dependent.
- Stage 1 packs of 19,533 and 19,960 exceed the 16,172 B scratch pack area by 3,361 and 3,788. Stage 0 rejects them before copying. Lifting the guard alone would overlap the decoder probability table.

## Reproduce

From this experiment use the offline toolchain, host Rust and Python environment of [M44](boot-budget.md#reproduction-and-limits). Put a private copy of its B m-bootloader tree in `scratch/B` including stage 0 outputs, stage 1 mboot.o, core.o and host libmboot.rlib (make build/upkr-test). Keep the macOS stat adapter on PATH. Set TOOLCHAIN, PI32V2_RUST, CARGO_HOME and CARGO_NET_OFFLINE=true. Supply a trusted Sleep3 fm1-base snapshot with BSP and its Python build dependencies.

```sh
python3 ble-boot/sizing/radio/measure.py /path/to/fm1-base
python3 ble-boot/sizing/radio/measure.py /path/to/fm1-base base gatt-log-small-bare
```

[measure.py](../../ble-boot/sizing/radio/measure.py) edits temporary copies, stops after unity compilation, relinks and checks map boundaries. It regenerates strip stage 0, checks the stock limit for both finalists and uses M44's raised ceiling for measurement. [greedy.py](../../ble-boot/sizing/radio/greedy.py) implements M44's local encoder. Every stream decoded byte-for-byte with the original Rust decoder. Release compression remains unknown. [echo_test.c](../../ble-boot/sizing/radio/echo_test.c) extends the snapshot's fake central with adjusted UUID and MTU expectations. All 69 host checks passed including connection, discovery, subscription gating and 1–20 byte echoes.

No hardware tests. Cold-start clocks, vector routing, DMA, calibration, watchdog and peak stacks remain unverified. A loader still needs bounded staging outside live memory, flow control and retries, authenticated authorization, board/format/length and integrity checks, teardown of radio, DMA and interrupts, and a trusted APP1 handoff. CRC alone cannot establish trust. No received bytes are executed.
