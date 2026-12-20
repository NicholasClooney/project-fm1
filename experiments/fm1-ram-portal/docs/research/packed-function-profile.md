# M50 packed profile of M47 bare GATT

The largest linked function is `hw_rx_service`, about 2,129 packed bytes including inlined BLE logic. The largest table is `ble_rf_prog`, about 1,687. Neither is spare space. The best new size probe saves **18 B** at a cost of **64 B more private RAM**. Keep M47 as the comparison point. No fit or timing claim.

## Accounting

Rebuilt [M47](rf-minimization.md) bare with the MBL call filter and official Upkr -9 -p 2. All figures are bytes without the outer wrapper. Stage 0 is uncompressed.

| Linked difference | Raw initialized | Flash |
|---|---:|---:|
| Stage 0 including decoder | 2516 | 2516 |
| BLE and startup remaining after emptying fm1_ble_rf_init | 14484 | 10711 including 8 header |
| Increment from restoring RF | 11904 | 6476 |
| Total | 28904 | 19703 |

The no-RF control reproduces M48's 13,227. The difference includes GC, inlining, layout and coding context changes. It cannot isolate all RF instructions. Even spending all 2,885 remaining flash bytes on RF would require cutting 3,591 of 6,476 before adding a loader. Stage 1 is 26,388 initialized + 4,288 BSS against 26,924 private (end 0x1c0a1a8 vs 0x1c09300). The 17,187 pack exceeds 16,172 by 1,015 before the separate 641 probability bytes. The stock reference link fails its boundary assertion. Sizing links raise the ceiling only for measurement.

Stage 0 map ranges relative to 0x1c02000, exclusive ends. The separate 80 B stage 0 BSS starts at the private limit.

| Hex range | Bytes | Contents |
|---|---:|---|
| 000–088 |136| startup |
| 088–12c |164| Upkr bit 116 and number 48 |
| 12c–2cc |416| config, P33, settle and wait |
| 2cc–6b2 |998| board, keys, GPIO, delay and restore |
| 6b2–6ee |60| fault, reset and ROM download |
| 6ee–8fa |524| stage0_main including inline unpack, checks and REC path |
| 8fa–97e |132| divide, modulo, memcpy and memset |
| 97e–9d4 |86| alignment, constants, strings and timer data |

Charging only 164 for the decoder misses inline work. Charging the entire 524 to it would include shared boot policy. No rescue removal assumed.

## Attribution

[cost.py](../../ble-boot/m50-profile/cost.py) replays the pinned stream's actual decisions and adaptive probabilities, checking complete stream consumption and exact filtered output. Each bit costs −log₂(probability)/8 bytes. Divide match cost equally among its output bytes, including across symbols. Charge literals to their output positions. Use non-overlapping initialized LLD map symbols plus the two 16 B ISR sections for zero-sized labels. Exclude BSS. Inlined callees stay with the caller.

Of 26,388 output bytes, 26,339 map to symbols (17,132.15 estimated bytes), leaving 49 in pooled constants, strings and gaps (42.88). Output total 17,175.03 plus end marker 1.25 leaves 2.72 against the actual 17,179 stream for finite-state coding and termination. Header stays outside this ranking.

| Rank | Symbol | Raw | Estimated packed |
|---:|---|---:|---:|
| 1 | `hw_rx_service` | 2852 | 2129.3 |
| 2 | `ble_rf_prog` | 4491 | 1686.9 |
| 3 | `fm1_ble_rf_exec` | 1948 | 1469.9 |
| 4 | `ble_start` | 1546 | 1152.2 |
| 5 | `fm1_rfc_before_187` | 1618 | 1083.0 |
| 6 | `boot_main` | 1192 | 963.5 |
| 7 | `ble_wl82_rx_irq` | 958 | 763.4 |
| 8 | `ble_wl82_event_irq` | 996 | 723.4 |
| 9 | `hw_rx_adv` | 968 | 707.6 |
| 10 | `hw_adv_program` | 810 | 535.3 |
| 11 | `flash_init` | 446 | 292.9 |
| 12 | `hw_adv_parse` | 248 | 198.6 |
| 13 | `mboot::platform::flash::read` | 232 | 184.7 |
| 14 | `ble_rf_agc` | 512 | 151.4 |
| 15 | `mboot::formats::app_read::<mboot::platform::flash::Chip>` | 176 | 138.7 |
| 16 | `cb_channels` | 184 | 135.2 |
| 17 | `fm1_rfc_dem` | 226 | 120.6 |
| 18 | `mboot::boot::identify` | 150 | 115.0 |
| 19 | `ble_ll_send` | 136 | 113.0 |
| 20 | `hw_stop` | 126 | 108.4 |
| 21 | `fm1_rfc_lut` | 122 | 105.7 |
| 22 | `ble_enable` | 120 | 94.6 |
| 23 | `ble_rf_fields` | 208 | 93.4 |
| 24 | `ll_lengths` | 124 | 91.6 |
| 25 | `fm1_rfc_vga_gain` | 138 | 83.5 |
| 26 | `fm1_rfc_en_set` | 98 | 80.2 |
| 27 | `hal_efuse` | 100 | 75.8 |
| 28 | `hw_adv_find` | 104 | 75.2 |
| 29 | `mboot::formats::top_find::<mboot::platform::flash::Chip>` | 92 | 74.1 |
| 30 | `att_len` | 94 | 73.8 |

Zeroing one span at a time before filtering with all addresses fixed saves **2074, 1682, 1443, 1115, 1074** respectively for ranks 1–5. These invalid images only check sensitivity. The same order survives this test. Probability adaptation, match sources and new parses affect later bytes. Neither the zero deltas nor the ranked costs predict additive removable bytes. Close ranks depend on how matches are assigned.

## Real PI32v2 relinks

[link.py](../../ble-boot/m50-profile/link.py) changes private copies only. Each row uses its own linked code, addresses, header and compressed stream. Raw and flash include stage 0. Overages use limits 16,112 flash, 16,172 pack and fixed private end 0x1c09300.

| Case | Raw | Stage 0 | Pack | Flash | Flash over | Pack over | RAM over |
|---|---:|---:|---:|---:|---:|---:|---:|
| reference |28904|2516|17187|19703|3591|1015|3752|
| ctrl |28972|2516|17169|19685|3573|997|3816|
| repeat |28528|2516|17314|19830|3718|1142|3376|
| outline |28952|2516|17208|19724|3612|1036|3800|
| init |28900|2516|17196|19712|3600|1024|3744|
| cal |28904|2516|17183|19699|3587|1011|3752|
| joint |28972|2516|17170|19686|3574|998|3816|
| decoder |28900|2512|17196|19708|3596|1024|3744|

- **ctrl** outlines ll_rx_ctrl. hw_rx_service falls to 2,072 but the new function costs 850 raw. Check ISR latency and stack before considering this.
- **repeat** turns 116 identical adjacent group 6 register records into one-byte repeat opcodes. Retain the raw value before live edits, re-read bit 14 and repeat each write and tick. Table falls to 4,027 but interpreter grows to 2,038 and compression worsens.
- **outline** separates burst, WWG and LUT2 helpers. Interpreter falls to 1,536 before counting helpers. **init** separates RF init from ble_start (1,034 + 508). Neither improves flash.
- **cal** separates rx_tune from before_187 (1,368 + 250) retaining calibration. **joint** combines cal and ctrl and saves 17 instead of 22. Savings of a few bytes may reverse with unrelated edits.
- **decoder** uses state − prob × (high + 1) on the low ≥ prob branch. This equals (256 − prob) × high + low − prob without underflow. The normalized state stays below 2²⁰ starting at zero and each decode reduces or preserves it. No bounds, CRC, failure path or REC changes. Moving stage 1 four bytes earlier costs nine packed bytes.

These are partial echo links. They retain M47's explicit delays and calibration path in source except for the no-RF control. Cycle timing, DMA, stack peaks, analog settling and on-device rescue remain unverified. The existing boot path and unpack CRC do not authenticate a received APP1. Additional linked costs remain unknown for trusted authorization and authentication, board, format, size, address and integrity checks, bounded non-overlapping RAM staging, flow control and retry, radio/DMA/IRQ teardown and validated entry with restored machine state. No received data executed. No hardware or flash operations.

## Offline reproduction

Use [M47's inputs](rf-minimization.md#reproduce-offline) with a private scratch/B, including make dependencies for stage 0 and the host test. Run from this experiment. Keep the M47 radio-sizing scripts at ec67401. The reference pack SHA-256 is pinned in cost.py.

```sh
python3 ble-boot/m50-profile/link.py "$base"
python3 ble-boot/m50-profile/cost.py --zero
scratch/B/build/upkr-test scratch/m45/gatt-log-small-bare.pack scratch/m45/gatt-log-small-bare.bin
python3 ble-boot/sizing/slim/check.py
```

All links passed the 69 echo checks and Rust byte comparison. M47 trace harness matched repeat and outline against the original for three seeds in both calibration modes (3,454 operations, 157 µs explicit delays, mocked bus and calibration). Reference and rebuilt decoder passed sampled damage and truncation checks (51,553 / 51,580 refusals, eight harmless accepts each). The separate slim host test passed 768 packets and error cases. It adds no transfer or trust code to these links.
