# Can FM-1 boot borrow a wireless stack from mask ROM?

Credit **0 B of verified savings** in both packed flash and private RAM. [Boot B -Oz](boot-budget.md) still exceeds them by 9,395 B and 15,648 B respectively. This is an evidence threshold, not an upper bound on undocumented silicon capabilities. No Wi-Fi loader was measured here.

## Which chip?

- [m-bootloader SPEC](https://github.com/jvitkauskas/m-bootloader/blob/f71b87f/docs/SPEC.md) identifies AC791N / WL82, PI32v2. It describes ROM USB download and callbacks supplied to the RAM loader, with incomplete ROM map and private state. These callbacks have no documented radio contract in normal boot.
- [Board report §1.1](https://github.com/aroum/fm1-custom-fw/blob/main/REVERSE_ENGINEERING.md) attributes QFN48 marking `JL C156211-11A-B` to AC7911B. Treat this as one board attribution. Neither the exact variant on every FM-1 nor the mask stepping of the target is established. [015 and 016](https://github.com/jvitkauskas/m-bootloader/blob/f71b87f/docs/STOCK-V15-V16.md) use different SDK bootloader builds. Those versions do not identify silicon.
- [JieLi SDK](https://gitee.com/Jieli-Tech/fw-AC79_AIoT_SDK) revision `d179b448` is the [BSP fetch script](https://github.com/hugelton/felucca-bsp/blob/HEAD/tools/get_sdk.sh) pin in the local Sleep3 source, including hash checks for two BT archives. The inspected [Tuya SDK snapshot](https://github.com/tuya/TuyaOpen-JieLi/tree/308788adad7b9f40ea7d720f367fa44b386902ea/chip/wl82/AC79_AIoT_SDK) is independent. Its recursive tree lists [maskrom_stubs.ld](https://github.com/tuya/TuyaOpen-JieLi/blob/308788adad7b9f40ea7d720f367fa44b386902ea/chip/wl83/AC792_SDK/sdk/cpu/wl83/maskrom_stubs.ld) for **AC792 / WL83** only. Do not transplant addresses.

## What the WL82 link actually shows

Under `cpu/wl82/`, `sdk_ld.c` selects SFC without SDRAM or the SDRAM layout. Both define `rom` at `0x02000120` with length `__FLASH_SIZE__`. This is the application flash region. In `sdk_ld_sfc.c:36–87,106–184`:

| Component | Link evidence |
|---|---|
| BLE | `liba/btctrler.a`, `btstack.a` are archives. The included controller script collects `.ble_rf_code` and `.ble_ll_code`, the host script `.ble_att_code` and `.ble_gatt_code`. Separate data and BSS scripts reserve runtime state. |
| Wi-Fi | `liba/wl_wifi.a`, `wl_wifi_sfc.a`, AP/STA variants and `wl_rf_common.a` exist. The script places `.wifi_text` in flash and collects data, BSS and a memory pool. |
| Calibration | `rf_trim` input sections can land in flash or RAM depending on configuration, with a movable option. RAM execution still needs a source image. |

These are placement rules. They neither prove every archive member is used nor exclude internal ROM calls. No matching fixed-address wireless service was identified.

In B, `B.o` supplies `fm1_ble_rf_exec` (2,098 B), `ll_ctrl` (72 B) and `att_midi_in` (94 B) inside initialized stage 1. These are individual raw symbols, not removable packed bytes. [BSP chip/fm1_ble_rf.h](https://github.com/hugelton/felucca-bsp/blob/HEAD/chip/fm1_ble_rf.h) describes shared Wi-Fi front-end startup, V15-derived register tables, trim inputs, VCO scan and timing-sensitive RAM bursts. Sharing RF hardware does not supply Wi-Fi networking or BLE protocol handling.

Reopen only with a matching mask map and PI32v2 calling convention, reset-time clock/PLL and trim requirements, IRQ ownership, DMA buffers, stack and private RAM ranges. Relink with wrappers and retained state, check stage 0 at `0x01C09300` and unpack scratch at `0x01C0A800`, then repack and compare.

## Recheck offline inputs and public sources

From the experiment folder with the [B map](boot-budget.md#reproduction-and-limits) in scratch:

```sh
rev=308788adad7b9f40ea7d720f367fa44b386902ea
sdk=https://raw.githubusercontent.com/tuya/TuyaOpen-JieLi/$rev/chip/wl82/AC79_AIoT_SDK
curl -fsS "https://api.github.com/repos/tuya/TuyaOpen-JieLi/git/trees/$rev?recursive=1" |
  grep -E 'truncated|maskrom_stubs|wl82/liba/(btctrler|btstack|wl_rf_common|wl_wifi[^/]*)\.a'
curl -fsS "$sdk/cpu/wl82/sdk_ld{,_sfc,_sdram}.c" |
  grep -E 'sdk_ld_|FLASH_SIZE|>rom|wifi_|rf_trim|btctrler|btstack'
curl -fsS "$sdk/include_lib/{btctrler/btctler_lib_text,btstack/btstack_lib_text}.ld" |
  grep -E 'ble_(rf|ll|att|gatt)_code'
grep -E 'fm1_ble_rf_exec|ll_ctrl|att_midi_in|__ram_end' scratch/B.map
```
