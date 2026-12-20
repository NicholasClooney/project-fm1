# FM-1 RAM Recovery Lab
仅实验，未上机。不要作为 Flash 固件安装。需要已备份数据的 FM-1、USB 数据线、Python 3、M-Flasher 0.9.2+（命令 m-flasher）。仅可信隔离网络测试。不要使用常用密码。启动器用一次性明文临时文件，正常退出会删除，系统异常可能留存。USB 和 RAM 中可见配置，无法保证清除所有副本。无认证 HTTP/UDP，无 Flash 写入功能。

1. 将 wifi.example.txt 复制为 wifi.txt，修改成同一测试网络的 SSID 和 WPA2 密码。只支持一个网络、可打印 ASCII。不要提交、分享或同步 wifi.txt。
2. python3 launch.py 仅验证。确认设备型号和备份后，FM-1 进入 DOWNLOAD MODE，运行 python3 launch.py --run。只调用 USB run-ram，使用上游 tools/run.py 地址。REC 退出。失败可关机重启。若不配置直接用上游 run-ram 加载 recovery.app 可手输。
3. 手机连接同一局域网，关闭客户端隔离，扫描屏幕上的网址二维码或用浏览器打开 http://设备屏幕显示的IP/ 。无需手机 CLI。测试页最多 204800 B，边接收边校验，立即丢弃。CLI 用法见 cli-probe。当前没有设备热点、扫码、BLE 接收、配网持久化或刷写。
4. 回归测试用 rustc --edition=2024 host.rs -o host 后运行 ./host，另一终端 node test.mjs 。主机模拟 TCP 接口，复用网页脚本与 Rust HTTP 处理器。test.py 是可选 Chromium 测试，未跑通环境。size.txt 为镜像字节数、LZMA 压缩估算、64KiB 算术余量，未包括加载器。radio-sizing 仅针对旧 UDP 版离线链接，不能上机。
5. 复现基于 https://github.com/jvitkauskas/m-apps commit aaa11fda4943d6578fa642f27bb64a3cce76073c 及其子模块，按上游准备工具链。D 指向解压目录，在干净源码根目录运行

    patch -p1 < "$D/portal.patch"
    cp "$D"/{http.rs,tcp.rs,wire.rs,index.html,qr.rs,template.in} apps/wifi/
    make build/fm1/wifi.app

tcp.rs 源自 apps/share/tcp.rs，缩小缓存。其余未修改源文件见上游对应提交。另附原型、兼容性评估和实验脚本，各子目录独立。

二维码版用动态 IPv4 URL 替换原联网状态页。二维码不含密码，不负责连接热点或身份验证。编译前后 75044 → 75076 B，使用同一 LZMA 参数 45267 → 45973 B。这里是替换界面后的净差。主机验证用 rustc --edition=2024 qrtest.rs -o qrtest 后执行 python3 check.py，需 qrcode、Pillow、zxing-cpp。103 个地址的矩阵和解码均通过。未验证物理屏幕、摄像头或设备联网。

## 导入说明

`recovery.app`（75076 B）不在本仓库中，请按第 5 步从源码重建（`make build/fm1/wifi.app`，产物即 recovery.app）。`launch.py` 需要把它放在本目录。个人 `wifi.txt` 已在 .gitignore 中，永不提交。

## M35 导入

2026-12-20 总包已导入：`rust-poc/`（`backup/` 已打补丁的 m-apps 源树，`phase2/` Backup 02 发布目录）、`slim/`、`bench/`、`recovery-lab/`、`hub/`、`checks/`、`historical-scripts/`、`FM1-Analyzer.html`、`BT-README.md`。说明见 [docs/development/handoff-2026-12-20.md](docs/development/handoff-2026-12-20.md)，研究结论见 [docs/research/](docs/research/README.md)。13 份原始 ZIP（含石器时代音乐，未获再分发许可）只在本机 gitignored 的 `scratch/archives/`，不入库。`tp/`（Sleep3 源码）未入库，与 `firmware/tidepool` 的差异见 [tp-diff](docs/research/tp-diff.md)。`recovery.app`、`.bin`、`.fwsc`、图片不入库。

## M60 离线传输对照

[BLE 批量确认、压缩直传与按需 Wi-Fi 第二层](m60/README.md)以 90,112 B 为统一模型，列出 PI32v2 独立链接尺寸、时间假设与切换阈值。未上机。

## M61 offline BLE study

[Joint sizing and evidence](m61/README.md) shows the smallest full model exceeds the slot by 1,729 B. Keep the FM-1 off. The USB instructions above do not apply to M61.

## M74 offline RF comparison

[The RF operation stream study](m74/README.md) compares complete costs including replay code and data.
[WL82 hardware evidence](docs/research/m74-hardware.md) explains why hopping, ACK and CRC earn no size credit.

## M72 offline PI32v2 assembly comparison

[SHA-256 leaf relinks](m72/README.md) compare complete packed PLAY images against M71 Both LTO.

## M68 offline BLE peripheral

[Virtual central and joint measurements](m68/README.md) cover a 90,112 B mock transfer. The packed model exceeds the slot by 3,655 B. No hardware access.

## M67 offline in-place expansion

[Two decoder layouts and phase limits](m67/README.md) show how overlapping input and output can fit private RAM. Both exceed the slot and block DMA while pinned.

## M66 offline joint image comparison

[Joint size and RAM comparison](m66/README.md) compares 12 complete links. The smallest exceeds storage by 1,596 B and private RAM by at least 9,636 B. Keep the FM-1 off.

## M60 离线传输对照

[BLE 批量确认、压缩直传与按需 Wi-Fi 第二层](m60/README.md)以 90,112 B 为统一模型，列出 PI32v2 独立链接尺寸、时间假设与切换阈值。未上机。

## M71 offline BLE image

[PLAY, RF and in-place expansion](m71/README.md) measures 12 PI32v2 links. The smallest needs 19,833 B in a 16,112 B slot. Keep the FM-1 off.
