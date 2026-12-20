# FM‑1 • Recovery A–E 尺寸实验

2026-12-20 ｜ 目标 AC791N / PI32v2 ｜ 仅编译及主机模拟，不可刷写

## 决策

继续双无线。按 64 KiB 假设预算，E 原型压缩体 45,965 B 加独立解码函数 1,144 B 共 47,109 B，算术余量 18,427 B。若两者分开按 4 KiB 分区分配，占 12 + 1 块，剩 3 块即 12 KiB。此为尺寸估计，两个独立链接的映像入口相同，不能直接拼接。解码端另需 8,270 B 概率表。32 KiB 上限仍无法直接加载该双无线镜像。没有验证永久保留区。

|实验|目标链接内容|未压缩 B|zlib B|LZMA B|低段静态 RAM B|
|---|---|---:|---:|---:|---:|
|A|RAM 入口、数据初始化、LCD 色块|768|661|651|556|
|B|BLE MIDI 配对及远程发现|43868|31271|28167|22348|
|C|Wi-Fi AP 和 UDP 发现，包含必要 BLE 底层|66032|47690|42775|32280|
|X|AP + BLE 远程发现|70180|50795|45558|33880|
|D|X + 分块接收、CRC、应答|70520|51079|45779|37992|
|E 原型|D + 模拟写入接口、读回及检查点|70684|51216|45965|42104|
|L|单独链接 fm1-base LZMA 解码函数|1144|1028|1018|0|

## 如何解读

用已有 fm1-base C 代码和 JieLi 编译器做实验，未改动 M-Bootloader 或重写 Rust。沿用原始布局模板，修改临时副本的链接脚本、入口、数据分节和垃圾回收。用 0x01C28000 作为代码入口，低段 0x01C0A800 起放运行数据。检查入口及链接大小，不沿用普通 XIP 安装包的完整硬件检查。低段列不是峰值内存，另需代码、栈、保留区和解压输入等。未验证时钟、中断向量、射频调度、Flash 配置、显示、地址依赖或实际启动。E 的写入回调在目标端未绑定，拒绝提交。无线栈原有持久化功能也没有做隔离。勿在设备上运行这些实验。

D 只处理固定 200 KiB 测试对象，按 128 B 分片，数据和校验码按半字节展开；尚无通用文件格式、会话、超时或吞吐量数据。E 复用 D 的接收器，主机测试以 1 MiB 数组模拟 Flash。覆盖丢块、乱序、重复、截断、校验失败、一次半写、50 次写完但未记录进度时重放。测试检查点由内存变量模拟，未验证真实掉电。UDP 和 SysEx 只在回调层模拟，没有手机或射频。上游 install_fast_test.py 是独立的原有 USB 协议测试，不是 E 的无线端到端测试。

**E 还不是完整 Recovery。** 没有应用级鉴权、签名验证、真实 Flash 驱动接入、备份导出与还原、持久化日志、完整 UI 或断电救援。CRC 仅检测损坏。下一步在不写入真机的前提下制作独立加载桩，核实 RAM 运行和解压，再加入真实后端和安全校验，重新计量整包。若完整双无线无法容纳，再比较 BLE 单通道。

## 复现

依赖 Tidepool-BT-Sleep3.zip 中的 tp/base（含 bsp），Linux x86-64、Python 3.12、Pillow、系统 cc、JieLi jieli-linux-toolchains-20260730.1。只使用可信源码与工具链。run.py 在临时副本中执行构建，不生成可安装包。results.json 记录输入构建脚本摘要和原始尺寸。decode.c 使用来自同一 base 的解压器，在主机逐字节验证七份目标映像并拒绝截断输入。主机测试独立于目标编译。

```sh
export JIELI_TOOLCHAIN=/absolute/path/to/jieli-linux-toolchains-20260730.1
BASE=/absolute/path/to/tp/base
python3 run.py "$BASE"
cc -std=c11 -O2 -Wall -Wextra -Werror -DLAB=5 check.c -o check
./check
FM1_INSTALL_TOOLS="$BASE/tools" python3 "$BASE/bsp/tests/install_fast_test.py"
```

源码参考 https://github.com/charlesvestal/fm1-base 和 https://github.com/jvitkauskas/m-bootloader/blob/main/docs/SPEC.md 。外部依赖不包含在压缩包中。
