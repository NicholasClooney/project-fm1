# M68 offline radio register study

Link radio.c with ble-boot/m61-joint/io/io.c and include radio.h. Run from the experiment
directory with host clang. Both checks use UBSan and bounds instrumentation.

```sh
sh ble-boot/m68-peripheral/radio/test.sh
sh ble-boot/m61-joint/io/test.sh
```

Use a fresh M61IO with failed zero and a bounded synchronous, non-reentrant
mock. Reads must supply a full unsigned word. Return exactly 1 per successful
access. Discard the epoch after any error. Never bind this study to MMIO.

## Local Sleep3 evidence

- bsp/chip/fm1_clock.h:27 identifies TIMER4 CNT at 0x10804. Read raw
  32-bit ticks only. The application assumes 24 MHz. Boot ownership, rate,
  progress and wrap interval remain unverified. bt/ble/ble_hw_wl82.c:222–228
  reports backward steps on the separate link clock.
- docs/bt/BLE-HW-FACTS.md §2.3 gives fixed channel column 6 = 0x2000 + ch.
  bsp/chip/fm1_ble.h:29–31,79–86 (digest in ble-boot/m59-rf/study.py) gives
  COLDATA then csync then COLCMD. Model link 0 with ordered calls to
  0x28020 and 0x2801C. Callback order cannot prove a physical barrier.
  This excludes advertising rotation, scanning and connection hopping.
- [M61 SPI](../../m61-joint/io/README.md) handles one RF upload word unchanged.
  The caller owns pair order and complete table coverage.

The host test checks counter wrap, one SPI transaction, all 40 channel
encodings, invalid channel, failed accesses and sticky refusal. TX and RX
always fail before any callback or buffer access, leaving RX length unchanged.
Never consume outputs after failure. No engine start, DMA, vector writes,
packet execution or hardware tests. A real transfer still needs calibrated
RF, verified channel tables and descriptors, timer and interrupt ownership,
bounded service before reuse, DMA visibility and independent drain evidence
through shutdown per [M58](../../m53-boot/irq-study/observations.md).
