# Layout by topic

Decided 2026-12-20 with the user (M77). Scope: fm1-ram-portal folder layout. Status: active.

**Decision.** Group the experiment by topic: `ble-boot/`, `wifi/`, `recovery/`, `tidepool-bt/`. Mission folders keep their mission number plus a topic word (`ble-boot/m71-play/`). The Wi-Fi portal v1 files leave the root for `wifi/portal/`. Tidepool BT notes and logs stay in this experiment under `tidepool-bt/`. Nothing is deleted: the BLE chain includes and runs earlier missions' code, so no folder is superseded.

**Why.** Around 20 loose root files and 15 top-level mission folders hide what is live. Mission numbers still match git history and docs, so keeping them costs nothing.

**How to apply.** New work goes in the matching topic folder as `mNN-topic/`. Scripts still run from the experiment root. Build output stays under `scratch/` with its existing names. Plan and move map: [layout-reorg](../development/layout-reorg.md).
