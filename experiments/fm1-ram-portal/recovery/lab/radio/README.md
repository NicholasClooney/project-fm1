# FM-1 无线管理程序的尺寸实验

**结论**　使用与 Tidepool Sleep 3 相同的 fm1-base 快照，给最小普通应用加上 Wi-Fi AP、BLE MIDI 配对和远程消息，已能编译链接。代码映像占 134,468 B，放进假设的 140 KiB 区域后还剩 8,892 B。如果按 4 KiB 擦除块向上取整，35 块中用了 33 块，仅剩 2 整块。**还不能判定完整 Recovery 放得下。** 该候选区也未获得跨固件写保护。

## 测量范围

四组 PI32v2 目标构建均通过 fm1-base 的应用静态检查。基础应用关闭 USB 音频，保留 USB MIDI、屏幕阅读器和平台启动代码，音频回调输出静音。增加的测试功能只有一个固定版本的发现请求和回应，未增加任何刷写命令。所有数值单位为 KiB，1 KiB = 1024 B。

| 配置 | 原始应用 | zlib 9 | XIP 的静态 SRAM | 若另加 text 的估值 |
|---|---:|---:|---:|---:|
| 无无线电基线 | 65.11 | 30.47 | 22.76 | 84.46 |
| BLE MIDI 配对和远程消息 | 102.63 | 57.24 | 31.21 | 130.10 |
| Wi-Fi AP，依赖 BLE 底层 | 127.70 | 75.99 | 35.77 | 159.70 |
| Wi-Fi AP + BLE MIDI 配对和远程消息 | 131.32 | 78.57 | 36.84 | 164.40 |

- AP 模式使用 fm1-base 自带无线栈，必须开启自带 BLE 栈。第三行关闭了 BLE 配对与远程消息选项，仍包含 BLE MIDI。不能把差值当成纯 Wi-Fi 驱动大小。
- 原始应用是工具链生成的 probe.bin，不含 OTA 容器和现有引导器。zlib 列只对该文件做离线压缩，未计解压器、工作空间、认证元数据、对齐和备用映像。它不证明现有加载器会解压这个格式。
- results.json 包含逐字节结果。sram 为 data+bss、pool 与 ramtext 之和。sram_plus_text 再加 text.bin，不重复计入数据段。这个和没有证明能重定位到 RAM，也不覆盖独立恢复程序的栈、保留区、DMA 地址要求或使用时峰值。普通应用的 app_slot 数字不代表 Recovery 可以占用的空间。
- 这是**普通 XIP 链接**的测量样本。Bootloader 的现有 SD STG2 文件上限为 32 KiB，连这里的双无线压缩结果也超过上限。不能把本实验的映像交给 STG2 执行。若沿用双无线栈，需要研究专用 RAM 链接、扩展加载入口或小型第一级装载器。无线帧 DMA 缓冲必须位于 0x01C20000 以下，需检查与引导器 RAM 的交集。
- 测试没有在设备上运行。未测实际连接、同时收发、速度、备份、断点续传、更新认证和掉电恢复。BLE 的底层配对本身不足以授权更新。后续应先验证隔离的 RAM 程序接收并核对测试数据，保留 USB 救援路径。

## 复现

使用 Linux x86-64、Python 3.12、JieLi jieli-linux-toolchains-20260730.1。fm1-base 取自 Tidepool-BT-Sleep3.zip 内的 tp/base，含 bsp 子模块，工具脚本版本见 results.json。向 run.py 传入它的绝对路径。通用的主机单元测试只需 C11 编译器。

```sh
cc -Wall -Wextra -Werror -std=c11 check.c -o check && ./check
export JIELI_TOOLCHAIN=/absolute/path/to/jieli-linux-toolchains-20260730.1
python3 run.py /absolute/path/to/tp/base
```

run.py 在临时副本中保留应用编译、链接和检查，省略 SDK 打包输入、升级加载器和固件包生成，结束时删除临时文件，只留下 results.json。请勿把探针源码作为固件安装。app.h 的存储映射只用于链接，真机上可能与现有配置冲突。主机 check.c 模拟平台接口，验证两种传输入口对正确请求的响应和对错误长度、错误字段的拒绝，不模拟射频。

参考 [fm1-base](https://github.com/charlesvestal/fm1-base) 和 [M-Bootloader 规范 §11.5](https://github.com/jvitkauskas/m-bootloader/blob/main/docs/SPEC.md)。
