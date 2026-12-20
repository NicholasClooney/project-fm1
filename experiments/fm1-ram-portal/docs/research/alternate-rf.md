# Alternative WL82 radio startup for PLAY boot

Keep [M45's custom bidirectional GATT](ble-budget.md) for now. No independent smaller RF startup cleared both budgets. Even skipping live calibration with a placeholder record costs **17,643 B**, 1,531 B over flash and 440 B over private RAM. The SDK alternatives failed to link. No hardware or flash operations.

## PI32v2 measurements

Same REC rescue, checked XIP and PLAY echo. Stage 0 costs 2,516 B. Official Upkr -9 -p 2 packs filtered stage 1 including an 8 B header. Flash total excludes the outer wrapper. Positive deltas exceed the 16,112 B flash slot, 26,924 B private stage 1 region starting at 0x01C029D4 (including BSS), or 16,172 B pack area before the 641 B decoder table.

| Path | Stage 1 raw | Pack | Flash total | Flash delta | RAM end | RAM delta | Pack delta |
|---|---:|---:|---:|---:|---|---:|---:|
| M45 bare | 27832 | 18129 | 20645 | +4533 | 0x01C0A748 | +5192 | +1957 |
| M45 strip | 28432 | 18545 | 21061 | +4949 | 0x01C0AB38 | +6200 | +2373 |
| Bare, calibration disabled | 23312 | 15127 | 17643 | +1531 | 0x01C094B8 | +440 | -1045 |
| Bare, RF init removed | 14484 | 10711 | 13227 | -2885 | 0x01C06E40 | -9408 | -5461 |

All four streams round-trip through M45's Rust check. The last two are deliberately incomplete links. Setting fm1_rf_cal_on to zero leaves OWN_TRIMS.x187 zeroed. The measured 3,002 B saving omits fetching and validating per-device trims, fallback and any code changes from supplying real data. Initialized bytes end at 0x01C084E4 but BSS still crosses the exception stack boundary at 0x01C09400. The no-RF control leaves only 2,885 B of incremental packed space for the whole replacement. Compression is nonadditive. Neither probe demonstrates RF, peak stack safety or a trusted transfer.

## Archive dependency test

Use the [official AC79 SDK](https://gitee.com/Jieli-Tech/fw-AC79_AIoT_SDK/tree/5fa84a9b2f723a5e9337ad79dc2ad741fc98fe2d/cpu/wl82/liba) pinned in [M-VAVE's notices](https://github.com/m-vave/fm1_open/blob/1c93fc6b3cf8a121b0cd1f96c117583972779087/THIRD_PARTY.md). With both WL82 archives available, force each exported root with LLD -u on the no-RF control, retaining section GC and LTO. Counts are distinct unresolved symbols after linking, without SDK service stubs. This tests dependency closure only. It supplies no calling convention, sequencing or IRQ ownership adapter.

| Root | Missing | Evidence |
|---|---:|---|
| wf_rf_common_init | 38 | shared radio configuration including DSSS thresholds |
| wf_rf_init | 18 | clk_get, wifi_get_xosc, PA and RF trim storage, sys_timeout_add_to_task, double helpers |
| quick_start_wifi_trim | 6 | RFIinitUseTrimValue, wifi_get_rf_trim_data, CRC16, zalloc, free, printf |
| wfa_pll_bank_scan | 2 | delay_us and printf. Only the VCO scan |
| bt_rf_analog_init / bt_reload_trim | 123 / 120 | controller configuration including classic LMP and TWS |
| bt_rf_init alone or with wf_rf_init | 156 | also local IRQ control, syscfg_read, OS tasks and timers |
| connectivity_wl82_bluetooth_start (FM1 engine alone) | 30 | heap bounds, ACL pools, syscfg and A2DP section registries, runtime helpers |

The first four are in wl_rf_common.a, the next three BT functions in btctrler.a. Some runtime helpers could be provided by other libraries. The result rules out a direct swap in this link, without establishing a minimum size for a port. No flash, RAM or unpack total can be claimed for these failed links.

[fm1_open](https://github.com/m-vave/fm1_open/tree/1c93fc6b3cf8a121b0cd1f96c117583972779087/sdk) exposes MIDI roles, scanning and connection management in sdk/include/fm1.h. Its libfm1_engine.a has one engine_startup.S.o, 201 defined external symbols and no exported standalone RF initializer or custom ATT registration found. llvm-size reports 383,626 text, 80,021 data and 118,678 BSS before GC. These are object totals only.

The [JieLi root license](https://gitee.com/Jieli-Tech/fw-AC79_AIoT_SDK/blob/5fa84a9b2f723a5e9337ad79dc2ad741fc98fe2d/LICENSE) is Apache-2.0. Check individual component terms and notices before reuse. M-VAVE's [GPLv3 APP exception](https://github.com/m-vave/fm1_open/blob/1c93fc6b3cf8a121b0cd1f96c117583972779087/LICENSE.md) is separate from its FM1-only proprietary engine permission and notice obligations. No vendor objects included.

## Open implementations checked

- [Optimist](https://github.com/w0ts/optimist/tree/7dd2f9ccc61bfc026df1075bfa276b1c558f0896/firmware/hal) uses VM 106/107/108/187 and the same V15 table as [felucca-bsp](https://github.com/hugelton/felucca-bsp/tree/033f8279df35af942973964fae01872be12759a1/chip), Git blob 2c4075e90c6906aab017e83f4685bafe438fc9cb. The BSP adds live calibration in fm1_rf_cal.h, already a C adaptation of JieLi with timeouts and Wi-Fi-only work removed. Optimist RF replay is GPL-3.0-only OR MPL-2.0, the table and BSP calibration carry Apache-2.0 notices. [w0ts/fm1-base](https://github.com/w0ts/fm1-base/tree/fd959f2795cdd5a65d9ea2f7b1838d7a1acc3810/bt/ble) shares M45's ble_ll.c blob 19a9c219fe92fe12fc98295a158c82fc93dd5930.
- Following [JIANT's implementation survey](https://github.com/juanjiant-bit/JIANT-BYTE/blob/main/docs/BLE_FEASIBILITY.md) to [fble](https://github.com/jmarianski/fble/tree/a0552884ab74ebc79b2384b0f653a607e4aef4bc), v1 uses binary JieLi libraries. v2 wraps Optimist, includes the same table via module2/ble_rf_tables.h and falls back to BSP calibration in fble2_mod.c.
- GitHub repository searches for AC79, AC791N, WL82, FM1 BLE and JieLi BLE found [fw-mini-sdk](https://github.com/Wilddiscodog/fw-mini-sdk/tree/d54f033ec852b016cc7aebb996fb805931cf9d67/cpu/wl82/liba) and [AC791N SDK](https://github.com/GizClaw/fw-AC791N_SDK/tree/eb04f1966cf2b7cbb72cbb54db906bcb293b5a4a/cpu/wl82/liba) still shipping the archive pair. [midimonitor](https://github.com/ignis32/midimonitor_fm1/tree/acde38e61c9678dfc7a1c3e73e1427e9874426d4) carries fm1-base and BSP patches. No distinct smaller WL82 controller identified in this search.

## Reproduce offline

Prepare M45's B build, check executable, bare linker script and both finalist ELF/bin pairs per [M45](ble-budget.md#reproduce). Set TOOLCHAIN and UPKR to the LLVM directory and official encoder executable respectively. With Pillow available, run from this experiment using read-only inputs and a fresh scratch/m48 output directory.

```sh
python3 ble-boot/sizing/radio/rf-links.py /path/to/Sleep3/tp/base /path/to/B/build \
  /path/to/m45/gatt-log-small-bare.ld /path/to/cpu/wl82/liba /path/to/sdk/lib/libfm1_engine.a
```

[The probe](../../ble-boot/sizing/radio/rf-links.py) runs M45's 69 fake-central checks on each temporary source copy, prints hashes and link status, and writes nm listings and full linker logs under scratch/m48. SHA-256 inputs in wl_rf_common, btctrler, engine order:

```text
09a0812bcbd36f3b8cc6c897db133bea9bdf8cea652ddbcfadacd94ec4240599
d98f2ad9d483cd2c103cab56c2760162edf92cc451a04e5668af02a590c95cb3
733a96c5d32e00244e31d7d7c36a4c1fb7646114f218526ee6a0964e56f94ea2
```
