# FM-1 RAM Recovery 02 · 只读实验
本版尚未真机验证。recovery.app 只能用 RAM 方式运行，勿当作固件安装。保留 M-Flasher 原备份 .bin 和配套 .json，不覆盖它们。无线镜像仅供比对，无恢复元数据。不要上传备份、Wi-Fi 配置或二维码。

## Mac 快速测试
1. 下载模式下先用 M-Flasher 另存一次完整 USB 备份。关机后直接重新进 DOWNLOAD MODE，避免中途启动 TP 引起存档变化。退出 M-Flasher 图形界面。
2. 把上次的 wifi.txt 复制到此目录，或照 wifi.example.txt 填写一个 WPA2 测试网络。电脑和手机接入同一可信隔离局域网。启动器需要 Python 3，默认用 /Applications/M-Flasher.app 内 CLI，其他平台需在 PATH 提供 m-flasher。
3. 在此目录执行 python3 launch.py 检查，再执行 python3 launch.py --run。会生成含明文凭据的短期文件，正常退出会删除。不要共享该文件。启动后无需 Terminal 确认，以设备显示为准。
4. 扫本次新码，用浏览器打开，按「读取完整 Flash」。HTTP 未加密，扫码链接含临时访问码，不能防窃听。若提示重新扫码，请重新扫描并打开新标签页。传输 CRC32 通过后，按「保存 .bin 文件」。若失败，关闭页面，重新进下载模式再启动。按 REC 退出或关机。
5. 用浏览器打开 FM1-Analyzer.html，选同一设备新 USB 和无线 .bin，目标是 1,048,576 字节完全相同。若不同，记录差异扇区、首处偏移和数量。不要用实验备份恢复。布局预检仅供研究，空白扇区不代表可用。
6. 正常重启核对 Tidepool 和存档。若卡住，关机重启并保留错误描述。

## 验证与源码
手机只显示芯片实测 ID 与已检查容量，不猜测固件名、MB 版本和电量。每次启动生成 48 bit 随机访问码，QR URL fragment 由网页转入自定义请求头。只在可信网络短时运行，关机结束会话。含 512 B 双读比对和末尾 4 B 大端 CRC32，浏览器先校验再剥除 CRC 保存原始数据。不能排除系统性读取偏差。此前 UDP 测试接口仍可用，无权访问 Flash。
主机验证通过 Chromium 模拟 390 px 宽度，合成 1 MiB，USB 对照完全相同及单字节差别，拒绝未授权访问。未模拟真机 TCP 驱动或 SPI 时序。独立分析器在 Chromium 375 px 检查 SHA-256，移动系统可能限制本地 HTML，请在桌面浏览器打开。实际备份只留本地。
- rustc --edition=2024 --test tests.rs -o rawtest && ./rawtest --test-threads=1
- rustc --edition=2024 host.rs -o mock && ./mock，另一终端运行 CHROME=/path/to/chromium python3 browser.py，需要 Playwright。
- rustc --edition=2024 qrtest.rs -o qrtest && python3 check.py，需要 qrcode、Pillow、zxing-cpp，103 个带访问码样本通过。
- m-apps https://github.com/jvitkauskas/m-apps 提交 aaa11fda4943d6578fa642f27bb64a3cce76073c 递归检出，按上游准备工具链。D 指向此目录，在干净源码根目录用 bash 执行

    patch -p1 < "$D/backup.patch"
    cp "$D"/{http.rs,raw.rs,tcp.rs,wire.rs,index.html,qr.rs,template.in} apps/wifi/
    make build/fm1/wifi.app

tcp.rs 来自 apps/share/tcp.rs，缩小了缓冲区。index.html 是嵌入页面。独立分析器是 FM1-Analyzer.html。

唯一的启动器是本目录的 `launch.py`（根目录旧版已删除）。它写入随机会话密钥并拒绝全零密钥，测试见 `test_launch.py`。
