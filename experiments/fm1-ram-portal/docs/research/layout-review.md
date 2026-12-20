# FM‑1 1 MiB Flash 与 64 KiB Recovery

**建议先在 RAM 测试。** 当前候选区 `[0xB9000, 0xC9000)` 占 16 个 4 KiB 扇区。Tidepool Sleep 3 的已声明对象没有重叠，仍无法保证跨固件、更新和重置后保留。区间右端均不包含。

| 核对项 | 结果 |
|---|---|
| Tidepool Sleep 3 | 16 个循环和配置占用至 0xB9000，下一对面板数据始于 0xDC000。蓝牙数据始于 0xDE000，OTA 暂存始于 0xE0000。候选区恰好贴着配置数据。 |
| M-Bootloader | 启动区为 [0, 0x4000)，不重叠。但候选区完全位于原厂 FM‑1 的 VM [0x93000, 0xE9000) 内。1.2 菜单的 WIPE USER DATA 会按当前固件声明擦除 VM、BTIF，可能清掉 Recovery。 |
| 原厂 OTA | 015 暂存起点 0xE3000 在区外。Elite 016 暂存起点 0xBA000 和请求 0xBEF00 均在区内。不能从 015 推断 016。 |
| 更换固件 | 旧应用尾部清理可跨进候选区。9 个现有源码快照中 6 个在此处有已知冲突。其余 3 个也未获真机验证。 |

仅就压缩数据而言，Rust Wi-Fi 实验版 38,731 字节，按扇区占 40 KiB。余下 24 KiB 尚需容纳加载、解压、头部和后续网络功能，不能直接当成可用功能预算。

下一步对确定的版本组合读取实际分区表，模拟 OTA、切换大应用、旧版擦除及恢复路径，记录全部擦写区间。安装器必须同时检查现有和目标布局。未验证前不向该候选区写入。

## 证据

- `tp/firmware/app.h:13–16`、`tp/firmware/fm1.toml:1–23`、`tp/base/tools/build.py:888–907`、`tp/base/bsp/chip/ota.c:15–18`、`tp/base/bsp/loader/ldr_core.c:220–245`。已核对五个文件的 SHA-256 与 `recovery-lab/analyzer/profiles.json` 的 Sleep 3 记录一致。
- `rust-poc/ma/m-bootloader/docs/SPEC.md:430–443,468–472,783–785`。本地源码为 3.0，其文档回顾了 2.3 及更早的擦除行为。未读取用户设备的分区表。
- `recovery-lab/analyzer/REPORT.md:1–15`、`rust-poc/deliver/sizes.txt`。所有结论限于源码及离线构建。
