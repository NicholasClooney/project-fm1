# PI32v2 boot and BLE RAM lifetimes

**Blocked.** Both [M47](rf-minimization.md) probes can clear stage 1 BSS over dead decoder storage in a scratch link. This requires exclusive use of the updater window and violates the stock private workspace rule. Flash still overflows, and the BLE vector writes enter retained memory. No target ran. Only the layout was changed.

## Measured bytes

Addresses throughout are hex offsets from 0x01C00000, ends exclusive. Flash counts stage 0 and the inner pack including its 8-byte header. The 16-byte wrapper stays outside the 16,112-byte payload budget.

| Link | Stage 0 | Stage 1 init end | BSS range | Pack | Total | Flash over | Pack over original 16172 |
|---|---:|---:|---|---:|---:|---:|---:|
| M47 bare |2516|90E8|90E8–A1A8|17187|19703|3591|1015|
| M52 bare |2512|90E4|A800–B8C0|17195|19707|3595|1023|
| M47 strip |2516|9340|9340–A590|17590|20106|3994|1418|
| M52 strip |2512|933C|A800–BA50|17601|20113|4001|1429|

M47 ran 3,752 / 4,752 bytes beyond 9300. Strip initialized bytes alone crossed it by 64. Both new links move stage 0 data up 128 bytes and retain its overflow assertion. Initialized slack to 9380 is 668 / 68 bytes. Moving all 4,288 / 4,688 B of BSS avoids the stacks but consumes space outside private RAM. The scratch cap grows by 1,492 to 17,664 B, leaving 469 / 63 B. Net flash cost +4 / +7 includes address and compression effects. No savings from reducing either stack. With a real flash fit even 16,112 − 2,512 = 13,600 B fits the original scratch cap. Never ship the enlarged guard or rely on ROM loading an oversized source.

## Phase checks

The [probe](../../ble-boot/sizing/radio/ram_layout.py) compares linker maps with the M44 B copy of v3.1 f71b87f (`tools/stage*.ld.S`, `src/startup.S`, `rust/src/{stage0,upkr,boot}.rs`, SPEC §§2,4,6,11). It guards 0000–2000, both loader slots 20000–28000 and 28000–30000, kit log 7F000–7FD80 and retained 7FD80–80000. The SDK envelope and ROM private use remain unverified.

1. **Entry through exit.** After exception return keep 2000–29D0 resident including rescue and imported helpers, 9380–9400 reserved (80 B used through 93D0), SSP 9400–9800 and SP 9800–A800. These are allocations only. Call depth, interrupts nesting during RF or RX, ROM stacks and high water are unknown. Preserve early config and REC before unpack, retained usb_update_mode and reset to ROM on failure.
2. **Copy then decode.** Packed source begins at 29D0. Copy completely to A800 before overwriting source with 26,388 / 26,988 bytes. Budget A800–ED00 plus ED00–EF81 (641 probability bytes, previously E72C–E9AD). Validate output room, decoded length, inverse call filter and CRC before entry. Decoder locals consume stack. Only after unpack returns may boot_main zero the relocated NOLOAD range, including .noinit.ble. No staged updater can coexist in A800–16800. Stock compatibility requires a separate solution.
3. **Normal path.** Preserve B's PLAY test after clear, board restore, SPI identify and 1 MiB check, width negotiation, mount, XIP and file CRCs, §6.5 header/context, SPI1 release, IRQ off and sync. WORK B780–B880 and APP B668–B780 remain allocated. Strip adds DISPLAY B880–BA14 and a one-second failure indication before rescue. B already omits the menu, SD, MIDI and staged dispatch. This does not implement [M43's menu design](../../../../docs/development/tidepool-wifi-loader.md).
4. **PLAY startup and receive.** Bare ble_rf_prog at 7C7C (strip 7ED4) uses 4,491 B. Keep all initialized bytes live, even after calibration. Both maps place fm1_ble_bc at A800 (48 B), bb A830–AE14 (4-byte aligned, control block +40 hex, two RX and two TX buffers per Sleep3 bt/ble/ble_hw_wl82.c), bll AE28 (356 B), PLL B08C (972 B), fm1_rfc B45C (144 B), bhs B580 (44 B), batt B5B8 (56 B), drv B5F0 (76 B). Keep DMA and handlers through shutdown. DMA reachability, clocks and calibration are unproven.
5. **IRQ conflict.** TIMER4 polls. Sleep3 bsp/chip/fm1_ble.h and fm1_irq.h attach IRQ 29 and 45 at 7FE00 + 4n, writing 7FE74 and 7FEB4 (bare wrappers 2E88 and 2E78). Both fall inside retained RAM. Neither directly touches the known header 7FE20–7FE48. Installing all 128 vectors would overwrite context and header. No evidence authorizes these words or proves vector relocation, reset safety or global enable state. Reject under full retention. Saving two words would need at least 8 B plus code and would still leave a reset hazard.
6. **Proposed staging only.** Reserve 30000–46000 for 88 KiB including trailer, directly in the final slot, with no second copy. Model 16–131072 B per M43, maximum end 50000. Keep the full runtime slot through 7F000 and low DMA 16800–20000 exclusive per [kit layout](../../rust-poc/backup/kit/app.ld.S). At 88 KiB the upper tail is 233,472 B before BSS, alignment and kit stacks (1,024 + default 16,384). Verify the actual APP1 map separately. This is a budget, distinct from the 77,816 B M43 example and the 28000 slim loader.
7. **Shutdown and handoff gate.** M47 only echoes and loops forever. No transfer, trust, teardown or jump cost included. Require bounded ordered writes, exact trusted length and digest, APP1 board 1 format 1, trailer and CRC. Stop new input and scheduling, mask IRQs, drain pending handlers and DMA, stop RF, clear pending state, restore proven vector ownership and peripherals, revalidate immutable bytes, disable watchdog and IRQs, establish 60 MHz LSB and sync. Block on unknowns. Keep rescue reachable on refusal or return. No live buffer may be released on disconnect alone.

## Reproduce offline

Use [M47's environment](rf-minimization.md#reproduce-offline) with its final ramp+slim+span+burst object and a private B copy. The measured gatt-log-small-bare.o SHA-256 is 183643d2b5b8126eaf76cf9a873a28f6769e5d6cb26d2cef937d5e1ca01e6758. From the experiment run

```sh
python3 ble-boot/sizing/radio/test_ram_layout.py
python3 ble-boot/sizing/radio/ram_layout.py scratch/m45/gatt-log-small-bare.o
for f in scratch/m45/gatt-m52-*.pack; do
  scratch/B/build/upkr-test "$f" "${f%.pack}.bin"
done
```

Temporary boot copies are discarded. Inspect scratch/m45/gatt-m52-* maps and linker scripts. Expect two BLOCK results. Host Rust decoding matched exactly, rejecting 51,578 / 52,796 damaged cases with seven harmless changes each. Tests include early zeroing, old probability offset, stack and loader collisions, oversized staging, vector writes, active updater and missing shutdown. RF trace variants, ble-boot/sizing/slim/check.py and recovery-lab analyzer and adapter Python suites also passed.
