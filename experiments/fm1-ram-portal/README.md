# FM-1 RAM Recovery Lab

仅实验，未上机。不要作为 Flash 固件安装。上机前先读 [wifi/portal/README.md](wifi/portal/README.md) 的安全说明和 USB/Wi-Fi 步骤 1-5。FM-1 保持关机，除非用户另有说明。

## Topic folders

Start here, then open the folder's README. New mission folders go in the matching topic folder as `mNN-topic/`.

- [ble-boot/](ble-boot/README.md): offline study of a RAM-only BLE boot image, one folder per mission (M50 to M74) with the headline number, plus shared size probes in `ble-boot/sizing/`. Start with M71 and M73 for the current PLAY image result. Keep the FM-1 off; the USB steps do not apply.
- [wifi/](wifi/README.md): the Wi-Fi upload path. [wifi/portal/](wifi/portal/README.md) holds the v1 QR portal, the safety notes and the USB/Wi-Fi steps 1-5. Also the patched m-apps tree, the one launcher in `wifi/phase2/`, Phase 3 and 3.5 upload tests and the CLI probe.
- [recovery/](recovery/README.md): recovery-region analysis, the Hub catalogue screen and the M60 transport comparison.
- [tidepool-bt/](tidepool-bt/README.md): Tidepool BT notes and checks.
- [docs/](docs/README.md): research, decisions, development notes and ideas.

## M35 导入
2026-12-20 总包已导入：`wifi/`（`m-apps/` 已打补丁的 m-apps 源树，`phase2/` Backup 02 发布目录）、`ble-boot/sizing/slim/`、`ble-boot/sizing/bench/`、`recovery/lab/`、`recovery/hub/`、`tidepool-bt/checks/`、`recovery/historical-scripts/`、`recovery/FM1-Analyzer.html`、`tidepool-bt/README.md`。说明见 [docs/development/handoff-2026-12-20.md](docs/development/handoff-2026-12-20.md)，研究结论见 [docs/research/](docs/research/README.md)。13 份原始 ZIP（含石器时代音乐，未获再分发许可）只在本机 gitignored 的 `scratch/archives/`，不入库。`tp/`（Sleep3 源码）未入库，与 `firmware/tidepool` 的差异见 [tp-diff](docs/research/tp-diff.md)。`recovery.app`、`.bin`、`.fwsc`、图片不入库。
