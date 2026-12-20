# BLE RF startup minimization

The smallest measured GATT boot is **19,703 B**, saving 942 B against the same official encoder. It still exceeds flash by **3,591 B**, unpack scratch by **1,015 B** and private RAM by **3,752 B**. The status strip takes it to **20,106 B**. All targets are scratch-only sizing links. None can boot within the stock limits.

## Linked totals

Start from [M45 bare GATT and strip](ble-budget.md), replacing the greedy compressor with M46's official Upkr -9 -p 2 and keeping the MBL call filter. Both raw and packed totals include stage 0 (2,516 B including decoder). Packed includes the 8-byte inner header, no outer wrapper. All sizes in bytes. Saved and overages below are for bare. Every row includes the modified RF interpreter.

| Changes | Raw | Packed | Saved | Flash over 16112 | Scratch over 16172 | RAM over | Strip packed |
|---|---:|---:|---:|---:|---:|---:|---:|
| base |30348|20645|0|4533|1957|5192|21061|
| ramp |29656|20143|502|4031|1455|4504|20557|
| slim |30212|20542|103|4430|1854|5056|20950|
| delta |29772|20732|-87|4620|2044|4616|21144|
| ramp+slim |29476|20020|625|3908|1332|4320|20421|
| ramp+slim+delta |28884|20126|519|4014|1438|3728|20542|
| ramp+slim+span |29036|19805|840|3693|1117|3880|20226|
| ramp+slim+burst |29356|19935|710|3823|1247|4200|20343|
| ramp+slim+span+burst |28904|19703|942|3591|1015|3752|20106|

Best bare stage 1 initializes through 0x1C090E8 exclusive but BSS takes the end to 0x1C0A1A8, past the private limit 0x1C09300 into the main stack. Strip ends at 0x1C09340 / 0x1C0A590, over by 3,994 flash, 1,418 scratch and 4,752 RAM. Packs alone are 17,187 / 17,590. Stage 0 would reject both. All stock links failed the stage 0 boundary assertion. Peak stack is unmeasured.

- **ramp** replaces the 778-byte WWG at byte 437 with one opcode. For i from 0 through 127, write window 0 entries 47,43,78,84,85,47 with i, min(i−20,63), i, low and high bytes of 8(i−10), then 128+i, modulo 256. Retain every tick and both passes.
- **slim** removes absent direct-read and single-LUT opcodes 0x89 and 0x8A, specializes group selection and burst capacity and trusts the pinned trim indices. **burst** further specializes group 5 to 16 writes and five fields, still precomputing values before IRQ masking and calling the RAM writer directly in this RAM link. Unsafe for arbitrary input or XIP relocation.
- **span** encodes untrimmed consecutive window entries in runs of six or more with op 0x94–97, start, count and values. Recompute both replay boundaries. Together with ramp the program drops from 5,795 to 4,491 B. The bare map's fm1_ble_rf_exec changes from 2,098 to 1,948 B. Other functions and alignment also affect the totals.
- **delta** encodes 219 group 6 writes as a shifted byte XOR against the preceding raw word at the same address. This saves 657 table bytes but hurts Upkr. The last raw value must stay independent of the live bit 14 read.

## Capture audit

Sleep3 bsp/chip/ble_rf_tables_v15.h describes an emulator capture of V15 boot 2, format 2 length 10,706 before format 3 packing. The following counts parse the bytes consumed by fm1_ble_rf.h. Size includes markers and the final stop. Counts expand the one replay and packed writes. Reads are explicit BBP window reads. Direct counts BBP writes. Rewrites count earlier destinations across the trace for registers, windows and direct BBP, excluding SPI. Same compares literal payloads before trims and readbacks.

| Group | Bytes | Reg | Window | Direct | Reads | Fields | SPI | Delay µs | Rewrites | Same |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|2|45|8|0|0|0|0|0|28|7|4|
|3|205|40|0|0|0|0|0|62|30|7|
|4|1912|20|1094|18|0|0|0|0|822|197|
|5|97|16|0|0|0|5|0|0|15|6|
|6|1337|267|0|0|0|0|0|0|249|138|
|7|57|10|0|0|0|0|0|0|10|6|
|8|124|22|0|0|0|2|0|67|21|4|
|10|950|86|1149|10|18|77|0|0|1228|549|
|11|993|53|0|0|0|5|512|0|53|18|
|13|75|0|12|0|0|12|0|0|12|12|
|Total|5795|522|2255|28|18|101|512|157|2447|941|

The header comment's 1,179 window and 26 direct writes count the stored pass. At offset 4,446 the replay reuses [437,2145), adding 1,076 window and two direct writes. Group 11's 711-byte LUT2 alternates commands E and D for 256 entries using 10 and 38 deltas. Of 167 adjacent identical writes, 116 occur in group 6. They may pace analog settling or retrigger hardware. No deduplication. Preserve delays 28, 62, 37 and 30 µs, A00 bit 14 reads, the group 5 critical section, all 18 reads and six read-modify-write marks. Opcode 0x8F already skips 3,537 stock transactions. No claim of stock trace parity.

device/bt_own.c enables live calibration. VM 106/107/108/187 contribute 5/17/12/67 field marks. Group 7 scans the VCO, then the interpreter substitutes the measured bank at 0x11938. The first 187 mark at 3,761 in group 8 triggers trim before writing 0x1191C. Non-187 fields still apply, then fm1_rf_cal.h applies the measured widths. Live LUT patches cover D entries 0–127 (bank) and E 128–223 (RX DC). Keep final attenuation reset and fm1_ble.h BT compensation.

### Speculative only

fm1_ble_rf.h identifies window D 04–09, 61–62 and D′ 09–0C (hex) as Wi-Fi IQ. Group 10 writes these 12 entries 16 times, including low-bit readbacks. BT takes compensation separately at 0x2FC08/0x2FC10. FM1_RF_WIFI_IQ controls remembering and restoring values, not the writes themselves. Group 13's twelve VM108 defaults are Wi-Fi per-rate gains per OWN_TRIMS. Calibration already omits RX IQ and saving 187. Shared initialization, commit strobes and timing remain uncertain. No evidence justifies dropping the BBP reload, analog ramp, LUT banks or any of these writes. No speculative savings credited.

## Reproduce offline

Use the [M45 environment](ble-budget.md#reproduce) in a fresh experiment scratch directory with its own B copy and stat adapter. Point base at the original unmodified Sleep3 snapshot and UPKR at an absolute path to M46's official binary (exoticorn/upkr a9e56d9d50d1f64cab7590f2c584a12b173e7715). The script pins both RF headers. Run from this experiment.

```sh
python3 ble-boot/sizing/radio/rf_trace.py "$base"
python3 ble-boot/sizing/radio/test_rf.py "$base"
python3 ble-boot/sizing/radio/rf_size.py "$base" base ramp slim delta ramp+slim ramp+slim+delta ramp+slim+span ramp+slim+burst ramp+slim+span+burst
for name in gatt-log-small-bare with-strip; do
  scratch/B/build/upkr-test scratch/m45/$name.pack scratch/m45/$name.bin
done
```

Each link reuses M45's output names and verifies byte equality with the Rust decoder. The last pair also passed the full damage and truncation tests. M46 recovery/boot-compression.py uses a fixed MIDI B digest and symbol set, so rf_size.py uses its byte accounting on these GATT maps instead.

The host harness extracts the real interpreter and burst writer from each temporary variant. It compares ordered traces including ticks at helper calls, fields, IRQ boundaries, reads, writes, LUT arguments, delays and calibration hooks for three synthetic input seeds in both stored and live modes. All nine builds matched (3,454 operations, 3,760 live trace lines). Calibration and bus helpers are mocked. No timing, analog behavior or hardware equivalence established.

M45 echo (69 checks), BLE stack, fake WL82 driver, remote parser, bootguard and ble-boot/sizing/slim/check.py passed. Sleep3 tests/bt/ble_vm_test.c references a missing ../firmware/src/system/bootguard.h and obsolete bootguard_begin API. Only the VM portion passed in a scratch copy omitting that include and the final boot decision block. The current standalone bootguard test does not cover that integration.
