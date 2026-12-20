# Tidepool BT · 实验版
普通播放界面短按 HOME 进入 Config，按 OCT + 或 OCT - 切换 AUTO SAVE，再按 HOME 返回。开关独立持久化，关闭时用 SAVE 保存混音。Blank Canvas 录音和删除仍直接写入。预设场景长按 HOME 3 秒保留随机组合。录音模式的 HOME 仍用于退出录音。
新版会记住每个 Scene 的手选 Loop。默认在最后一次修改 2 秒后自动保存，切换期间和录音中延后。SAVE 灯熄灭后再断电。按 PLAY 暂停保留组合，恢复后等待 PLAY。SEQ 自动编排不会逐步覆盖手选组合。使用 TDP9 设置格式，读取旧 TDP8，降级后旧固件可能不识别新设置。网页保存依赖浏览器本地存储，请使用同一浏览器和文件地址。
仅适用于 M-VAVE FM-1。第三方开发构建 FM-1_8600，构建标识 34370A25。没有在真机上刷写或验证声音、射频、配对持久化、功耗或长时间播放。固件包不含原厂恢复镜像。保留了原录音槽地址，但刷机仍可能导致数据丢失或设备无法启动。先备份录音，确认硬件版本兼容并准备可用的恢复包。若不确定，请只试网页。

在桌面 Chrome 打开 Tidepool-BT-Config.html，点击开启。蓝牙列表是虚拟设备，声音走电脑当前音频输出。真机上先将耳机或音箱置于配对模式，调低音量。在普通播放模式按 FX，首次打开会扫描。OCT +/- 选择，SAVE 连接，显示 STREAMING 后按 FX 退出，再打开循环并按 PLAY。再次进入后 SAVE 断开，SEL 重新扫描，EDIT 查看已保存设备，ENV 关闭蓝牙音频并退出。录音时请先退出录音模式。没有启用开机自动连接。蓝牙音频有延迟。

## 构建与安装
解压后进入 tp，源码已包含 base 和 bsp 的快照。原 README 中的在线安装链接只会安装上游版本。Linux x86_64 的开发环境依赖见 README.md 和 base/README.md。
```sh
python3 base/tools/build.py firmware --host
firmware/build/host/tidepool_host firmware/tests/bluetooth.txt firmware/build/host
# Emscripten 7.0.5
python3 base/tools/build.py firmware --web
python3 -m http.server 8000 --directory firmware/build/emu
```
另开终端进入 tp。构建真机包需要 JieLi 工具链和 SDK。
```sh
sh base/tools/get_toolchain.sh
sh base/bsp/tools/get_sdk.sh
AC79_SDK=~/.jieli/ac79-sdk JIELI_TOOLCHAIN=~/.jieli/toolchain python3 base/tools/build.py firmware
```
使用随附开发包时无需重新编译。以下命令会启动真机安装流程，仅在确认备份和兼容性后使用。连接 USB 数据线，保持供电，按提示确认，写入期间勿断开。
```sh
python3 -m pip install mido python-rtmidi
python3 base/tools/fm1_install.py ../Tidepool-BT-Config.fwsc
```
上游 pjh-133/tidepool-fm1、charlesvestal/fm1-base、hugelton/felucca-bsp 的 main 快照。许可见各目录。修改在 firmware/app.c、app.h、fm1.toml、tide_bt.h、config.h、tests。basic 测试增加第二次 FX 以退出菜单。模拟测试共九组，浏览器实测 Chromium 131。附带 bundle.py可在包根目录重新生成单文件网页。
