# M53-1 IRQ ownership

[M58 observation protocol](observations.md) checks offline reset, polling and DMA captures.

**BLOCK boot vector writes.** The FM1 application takes over the table after
handoff. Its linker excludes the table from ordinary allocations and the
application deliberately protects it after setup. Neither fact grants a
boot-time lease. The two BLE words miss every named handoff field, but both
remain inside the retained range. Offsets below are hex from 0x01C00000,
with exclusive ends.

## Before any future boot write

**BLOCK until both independent ROM entry with a broken boot image and a
same-unit restore path are proven for this FM1.** This is separate from IRQ
ownership. No destructive test or device access is part of this study.

- [SPEC §§4.2–4.3](../../../wifi/m-apps/m-bootloader/docs/SPEC.md) and the
  M45 reference copy agree. REC needs working boot code to scan the key,
  set the retained marker and reset. Menu or MIDI requests need running
  software. None covers failure before the first instruction.
- USB_KEY targets mask ROM independently. §4.3 reports SMK-37 Pro success,
  with timing tolerance unresolved. Missing here are board and mask
  compatibility, electrical validation and repeatable cold entry on this
  unit attributable to ROM before boot, without a software marker.
  Acknowledge alone is ambiguous. Confirm ROM identity (4C4A:8057,
  WL82 UBOOT1.00) and independent operation without damaging boot.
- [Matching same-unit 1 MiB backups](../../../docs/decisions/2026-12-20-recovery-order.md)
  establish read agreement. Enumeration and backups leave the return path
  unproven. Require evidence that the independent route supports a trusted
  recovery tool for this unit, its complete known-good image and unit data,
  interruption recovery, exact readback and normal cold boot with saved
  state intact. Keep blocked if evidence is unavailable.

## Where the reservation comes from

1. **ROM to boot.** SPEC §§2.1, 3, 6.1 and 11 require preservation from
   7FD80 through initialization, warn against assuming gaps are available
   and leave ROM-private memory and entry IRQ state unresolved. The
   [M53 policy](../../../docs/development/independent-boot-plan.md) fences that range except
   named ABI operations. [Boot entry](../boot/startup.S) masks at the
   continuation after rti. That leaves a pre-mask question. The
   [radio model](../radio/model.py) enforces a narrower allocation window
   [2000,9400) for every vector store. This rejection is a policy check,
   with no evidence of an immutable hardware write prohibition.
2. **SDK application layout.** In the local [M46 Tuya snapshot](../../../docs/research/rom-wireless.md)
   308788ad, cpu/wl82/sdk_ld_sfc.c:14–52,244–249 and
   sdk_ld_sdram.c:10–47,294–299 put the end of ram0 at
   7FE00 − 128 − 52 = 7FD4C regardless of TLB size. The SDK .boot_info
   region ends at UPDATA_BEG 7FD80. Distinguish that 52-byte allocation
   from the incoming context at 7FE08. Both scripts select _start and
   place startup.S.o text. The complete tree lists setup.c, asm/startup.h,
   asm/irq.h and cpu.a under WL82 but no standalone startup.S. Only the
   linker inputs' names and placement are visible here. The inspected
   scripts and driver/cpu/wl82/system.ld supply no routing or reset ABI.
   No startup object or guessed ROM routine used.
3. **Standalone application takeover.** M45 fm1-base snapshot, SHA-256
   prefixes below. device/app.ld (4e45ed9bf06a002a) ends NOINIT at
   7FD50, four bytes above the SDK boundary. Its reservation comment
   groups boot info, mailbox and vectors. RAMTEXT starts at zero and
   extends through boot code to 8000. This app cannot promise a return
   to intact boot RAM. bsp/chip/crt0.S (1e733720596049cf) masks interrupts,
   saves the incoming r0 pointer in debug RAM, switches stacks and calls
   fm1_cstart. Saving a pointer preserves no pointed-to bytes.
   device/main_fm1.c:1845–1899 (15f4d7c8d8b93cc3) checks reset and boot
   guard, initializes IRQs before BSS, then later clears the mailbox.
4. **Active app.** bsp/chip/fm1_irq.h:29,95–122 (604ab4ff6e46b852)
   disables CPU0 sources, clears latch/debug state and fills 128 words
   at 7FE00 with fatal handlers. fm1_ble.h:71,254–257 selects event 45
   then RX 29. Attachment stores a handler then sets ICFG priority and
   enable. fm1_guard.h:105–115 (ab52cd85ede39c22) defines CPU0 write
   protection for [7FD50,80000). device/radio.c:110–112 explicitly unlocks,
   attaches and relocks. This is application policy. Guard state across
   resets and other writers remain unknown. SPEC §11 requires reset
   instead of return for interrupt-using RAM apps.

## Synthetic alternatives

Run from the experiment directory. Six ownership and fourteen radio tests
passed with Python's standard library.

```sh
python3 -B -m unittest discover -s ble-boot/m53-boot/irq-study -v
python3 -B -m unittest discover -s ble-boot/m53-boot/radio -v
```

| Candidate | Result |
|---|---|
| Full initialization | Slots 2–7 alias context, 8–15 header, 22–24 required zero fields. Third store reaches context. Restoring just BLE leaves 126 changed words in the synthetic table. |
| Borrow only 29 and 45 | [7FE74,7FE78) and [7FEB4,7FEB8) are unnamed. For both install orders crossed with both restore orders, three of five boundaries expose changed words if reset retains RAM. Even perfect masked cleanup cannot cover interruption. All 128 individual first stores and full initialization still fail the actual model. |
| Private table | [3800,3A00) fits after the [round-two DMA hypothesis](../radio/README.md). Moving down to 3600 collides. Fixed dispatch still sees neither private entry. No documented base selector, trampoline or ROM delegation found. |
| Leave vectors untouched | Keep polling as a separate hypothesis. [Existing timing tests](../radio/README.md) cannot prove masked pending retention, ACK races, coalescence, earliest slot reuse or worst-case response. Deferring IRQs to an independent reset-only application changes when reception is possible and cannot supply PLAY boot reception. |

## Evidence still needed

First obtain the matching mask and startup contract for vector fetch,
both cores, allowed lifetimes, reset retention and protection state.
Require explicit ownership or documented redirection before any vector
experiment. Under separate authorization, observe cold, software and
watchdog entry through rti, first mask, handoff and rescue with a trusted
RAM-only probe. Compare retained ranges and pending, guard and core state
at each boundary without collecting private contents. Check for stale
dispatch after reset and late DMA after shutdown. For polling, measure
masked event visibility, simultaneous RX/event and ACK races, shortest
reuse and maximum service delay under contention including watchdog work.
Any unbounded latency, lost event, unexpected mutation or unknown owner
keeps the route blocked. No hardware conclusion follows from these tests.
