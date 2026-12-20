# M74 WL82 BLE engine reuse

The local driver relies on hardware for CSA #1, ACK and retry, and BLE
packet CRC. Credit no size saving. [M68](../../ble-boot/m68-peripheral/README.md) has no
working packet backend, and these event functions do not replace RF
startup writes or calibration. See the [M74 comparison](../../ble-boot/m74-rf-stream/README.md)
for measured operation-stream costs.

## Evidence and limits

Paths below are relative to the offline Sleep3 snapshot's tp/base.
The SHA-256 of bsp/chip/fm1_ble.h matches the [M59 pin](../../ble-boot/m59-rf/study.py).
The driver contract is bt/ble/ble_hw.h lines 2–13. Line numbers below
refer to bt/ble/ble_hw_wl82.c (SHA-256 prefix 87780991261f451b) and
docs/bt/BLE-HW-FACTS.md (c5f557c4d290c28d). These are driver assumptions
and prior observations. M74 made no device observations.

- **Hopping.** Driver lines 289–320 populate frequency tables and the
  channel map. Line 532 programs connection column 6 with mode 0x8000
  and the hop increment in both bytes (notes 96, 246). This supports
  automatic CSA #1 only. Software still applies map changes at the
  instant boundary (995–1004). [M68 radio](../../ble-boot/m68-peripheral/radio/README.md)
  exercises fixed channels only. Its trace cannot verify remapping or
  timing across missed events.
- **ACK and retry.** Notes 298–305 assign SN/NESN to the engine.
  Driver lines 601–659 retire a queued PDU when bit 0 of its own TX
  buffer control returns to one. RXSTAT bit 8 alone cannot release it.
  Software tracks ownership, refills buffers and checks repeats (975).
  The [M68 model](../../ble-boot/m68-peripheral/ll/README.md) withholds NESN when RX is full.
  Hardware acceptance before software has room could lose data. Require
  buffer capacity and service bounds through retries and shutdown.
- **Packet CRC.** Driver lines 374–375 and 509–510 load advertising
  and connection CRCInit into CRCWORD0/1 (notes 139, 240). Lines 946–971
  count only RXSTAT low nibble 1 for supervision. The interface omits
  CRC bytes. M68 ll.c line 97 compares the seed, with packet validation
  already external. There is no software packet CRC loop to deduct.
  This gives no evidence for payload integrity or image authentication.

A replacement needs an equivalent joint link including engine setup,
tables, buffers, interrupts and drain handling. Check channel sequences,
lost ACKs, duplicates, full RX and corrupt packets against the model,
then account for packed storage and peak live RAM. The [M58 ownership
questions](../../ble-boot/m53-boot/irq-study/observations.md) remain open.
