# JieLi WL82 RF leaf costs

Keep [M47 bare GATT](rf-minimization.md). Calling the SDK PLL restart saves **2 packed bytes** with identical raw size and RAM use. Even this unverified substitution misses flash by 3,589 B. A real delay and a bounded RAM logger resolve the SDK VCO scan, but its failure handling differs from the BSP. No hardware test or deployable image.

## Mixed links

All four PI32v2 builds retain the M47 replay, live calibration, BSP scan loop, timeout handling, LUT patching, REC rescue and PLAY echo. The three experiments change calls inside the temporary BSP header. No forced roots here. Stage 1 raw excludes BSS. Pack includes the 8-byte header and filtered Upkr -9 -p 2 stream. Total adds 2,516 B of stage 0, excluding the outer wrapper. The last three columns show excess over 16,112 B total, 16,172 B pack and the private RAM boundary 0x01C09300 (26,924 B from 0x01C029D4, including BSS).

| Case | Raw | Pack | Total | Δ M47 | Flash over | Scratch over | RAM over |
|---|---:|---:|---:|---:|---:|---:|---:|
| control | 26388 | 17187 | 19703 | 0 | 3591 | 1015 | 3752 |
| pll | 26388 | 17185 | 19701 | -2 | 3589 | 1013 | 3752 |
| cca | 26456 | 17253 | 19769 | 66 | 3657 | 1081 | 3816 |
| both | 26456 | 17261 | 19777 | 74 | 3665 | 1089 | 3816 |

- **pll** calls set_pll_rn_en in place of fm1_rfc_rn_en. Each occupies 52 B. llvm-objcopy exposes the original 22 B TIMER4 fm1_delay_us as delay_us without a wrapper. The control raw SHA-256 still matches M47. The BSP expects 5, 5 and 100 µs waits. The linker identifies three delay call sites in [M48](alternate-rf.md)'s missing-service log. It cannot verify arguments, register ordering, clock assumptions or settling time.
- **cca** calls confg_cca_for_trim at the original calibration sites. Its 52 B entry replaces an 88 B function, but the map shows 154 B in .rf.text.cache.L2.rf_trim including BBP helpers. The study linker collects .rf.text* inside .text before extraction. Omitting that section silently understates the pack even when the decoder round-trip passes.
- Both substitutions assume void(void) per the BSP counterparts. No verified vendor ABI, trace equivalence, stack high-water mark or RF results. The 2 B difference is sensitive to layout. No savings credited to a working boot.

## Forced dependencies

These retain **all** BSP code and add one LLD -u root with section GC and LTO. The added functions are linked but never invoked. Deltas measure incremental retention including alignment and compression interactions. Do not subtract them as replacement savings.

| Root | Raw | Pack | Total | Δ M47 | Flash over | Scratch over | RAM over |
|---|---:|---:|---:|---:|---:|---:|---:|
| set_pll_rn_en | 26440 | 17204 | 19720 | 17 | 3608 | 1032 | 3800 |
| confg_cca_for_trim | 26544 | 17294 | 19810 | 107 | 3698 | 1122 | 3904 |
| get_wfa_pll_bank | 26392 | 17189 | 19705 | 2 | 3593 | 1017 | 3752 |
| log-get_wfa_pll_midbank | 27120 | 17720 | 20236 | 533 | 4124 | 1548 | 4576 |
| log-wfa_pll_bank_scan | 27384 | 17879 | 20395 | 692 | 4283 | 1707 | 4888 |
| adc_pp_tune | 26904 | 17455 | 19971 | 268 | 3859 | 1283 | 4264 |
| dem_filter_dc | 26636 | 17370 | 19886 | 183 | 3774 | 1198 | 4000 |
| wf_rx_tune_test | 26672 | 17362 | 19878 | 175 | 3766 | 1190 | 4032 |
| txiq_tune_soft | 28104 | 18053 | 20569 | 866 | 4457 | 1881 | 5464 |
| rxdc_tune_soft | 27296 | 17764 | 20280 | 577 | 4168 | 1592 | 4656 |

With only delay_us, midbank and scan each lack printf. The log- rows include a 450 B printf using Sleep3 ble/shim/misc.c's limited formatter and a volatile 96 B last-message buffer. It truncates, skips line breaks and has limited conversion support. No UART, watchdog servicing or timing guarantee. The scan itself occupies 352 B. The tiny get_wfa_pll_bank result has no populated vendor table in this isolated link.

Sleep3 bsp/chip/fm1_rf_cal.h documents the vendor no-change top of 15 versus BSP fallback 63 with an error, unbounded estimator and RC waits, and signed-byte wrapping in full TX IQ. Retain BSP behavior. A whole scan would also need the measured bank table handed back to group 7 and subsequent LUT generation. The linker cannot establish that contract.

Distinct missing symbols after delay_us, with both [M48 archives](alternate-rf.md#archive-dependency-test) available:

| Root | Missing | Remaining dependencies |
|---|---:|---|
| quick_start_wifi_trim | 6 | printf, CRC16, RFIinitUseTrimValue, free, wifi_get_rf_trim_data, zalloc. Logging leaves five |
| wf_rf_init | 17 | also PA data, clocks, timer, floating-point helpers |
| wf_rf_common_init | 37 | also shared PHY thresholds and configuration |
| bt_reload_trim | 120 | controller settings, LMP and TWS |
| bt_rf_init | 155 | also OS, IRQ and persistent configuration services |

No byte estimates for failed links. Storage provenance, per-device validation, fallback and controller ownership remain open. No heap, trim or success stubs added.

## Reproduce offline

Use [M47's environment](rf-minimization.md#reproduce-offline) with a private scratch/B copy including build outputs, Pillow, host rustc, TOOLCHAIN and UPKR. Use the pinned [M48](alternate-rf.md#reproduce-offline) SDK pair locally. From this experiment, with fresh scratch/m51-links, run sequentially:

```sh
python3 ble-boot/sizing/radio/test_rf.py "$base"
python3 ble-boot/sizing/radio/jieli.py "$base" "$sdk"
python3 ble-boot/sizing/radio/jieli.py "$base" "$sdk" --logged
python3 ble-boot/sizing/radio/test_jieli.py
for n in control pll cca both; do
  scratch/B/build/upkr-test scratch/m51-links/$n.pack scratch/m51-links/$n.bin
done
```

The [probe](../../ble-boot/sizing/radio/jieli.py) pins inputs, verifies retained symbols and allocated sections, checks each pack against raw bytes with M45's Rust decoder and leaves logs and maps in scratch. Its output adds the exclusive RAM end before RAM excess. The [regression test](../../ble-boot/sizing/radio/test_jieli.py) checks both tables against those artifacts. M45's 69 fake-central checks run per compilation. M47's host traces mock calibration and cannot validate vendor code. Keep SDK inputs and linked artifacts private.
