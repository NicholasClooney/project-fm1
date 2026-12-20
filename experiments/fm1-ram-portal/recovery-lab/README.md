# FM-1 Recovery Lab · 2026-12-20

**决策：暂不划定全机通用 Recovery 分区。** 测试的 9 个源码版本中有 7 个与 [0xB9000, 0xDC000) 冲突。即使缩到 64 KiB，仍有 6 个冲突。两个 Tidepool 版本只通过了静态排查。未测试原厂 V15/V16。这里没有刷机程序、可安装的 Recovery 或真机安全认证。

## 三项交付

1. 打开 FM1-Preflight.html 查看离线安装前提示。可直接选源码样本预览，或选择 .fwsc 按 SHA-256 匹配已知构建。文件不上传。网页收录 Sleep 3 和三份 MOSS 实验构建的指纹，其他二进制一律未知。若手上只有安装器 HTML，请选择布局预览。分区终点需看当前机器原应用的布局，无法确认时保留「未知」。已知重叠、未迁移、未知包和未知旧分区都阻止；其余交人工复核。此页独立运行，尚未接入已有 Install 按钮。Node 测试使用模拟 DOM，未验证实际浏览器显示。
2. analyzer/REPORT.md 列出源码证据与预留区矩阵。CLI 使用见 analyzer/README.md。核对目标包之外，还要看旧包和安装器。举例：从终点 0xCE000 的大应用换到标准槽，若安装器擦除旧尾部，候选区前 84 KiB 可能被擦除。静态空白、一次读到全 FF、同名文件均不能证明可长期保留。
3. radio/README.md 记录四组目标编译和测试源。带 Wi-Fi AP 和 BLE 的普通应用 134468 B，压缩后约 78.6 KiB。只有发现消息。未做 RAM 链接、无线实测、鉴权、备份、安装或断电恢复。现有 SD Stage 2 入口上限是 32 KiB，不能直接加载该映像。建议先验证小型 RAM 启动桩与压缩镜像，优先选用显式预留区的 Tidepool 测试构建，不承诺兼容所有 FW。

## 自动适配实验

adapter/reserve.py 支持源码可用、存储表为字面量的 fm1-base 项目。无 --out 只生成差异，返回 2 表示需改，1 表示拒绝或失败，0 表示布局步骤完成，均非可刷授权。指定全新输出目录后复制源码，修改副本并生成 reservation.patch。--build 会执行该项目自带构建脚本，仅用于可信源码。自动核对编译得到的 store_probe.ll，生成 layout.json。仅改变存储位置，**不搬迁设备里的旧存档**。不要向含旧数据的设备写入这些实验构建。

实验源码为 https://github.com/theowecker/fm1-moss 的 ee713ea74b30948b1bc19b313f953361deddc953，base 使用 Tidepool-BT-Sleep3.zip 中 tp/base 的快照（含 bsp），未宣称与上游发行包一致。按 fm1-base 文档安装工具链。Linux、Python 3.12、JieLi 20260730.1，设置 JIELI_TOOLCHAIN 和 AC79_SDK 后，从本目录执行：

```sh
python3 adapter/reserve.py /path/to/moss --end 0xD8000
python3 adapter/reserve.py /path/to/moss --end 0xD9000 --preserve-sleep3 --out /tmp/moss-lab-new --build
python3 adapter/reserve.py /path/to/moss --preserve-sleep3
python3 adapter/reserve.py /path/to/tp --app firmware
(cd adapter && python3 -B -m unittest)
(cd analyzer && python3 -B -m unittest)
node adapter/test_page.cjs
```

| 预留 | MOSS 存档 A/B 对 | 结论 |
|---|---|---|
|124 KiB|保持 0xD8000|不必搬这个对象，但普通双无线探针大于该区|
|128 KiB|0xD8000 → 0xDA000|目标编译通过；需迁移；普通双无线探针仍超出 3396 B|
|140 KiB|0xD8000 → 0xDE000|目标编译通过；碰撞 Sleep 3 蓝牙，启用保护后拒绝|

两份改版各通过 23 个上游 host 情景，见 adapter/evidence。模拟器按对象测试功能，无法证明实际 Flash 写入安全。完整 DSP 压力测试未计入。--preserve-sleep3 只排除新增地址与 Sleep 3 的 20 个对象碰撞，不处理已有共用地址、其他固件数据或迁移。复杂布局、间接写入、二进制 SDK、复位擦除与升级路径需专项审查。脚本不能推断全部写入。移植前必须先备份旧数据到设备之外并验证恢复。新固件不应在旧地址自动读取可能已被 Recovery 覆盖的内容。

## 下一道验证

建立模拟 Flash 写入日志，覆盖升级、降级、录音满载、配对、出厂重置和断电恢复。分别验证原版布局与改版布局的对象导出、迁移、回滚。只有确认受保护区和用户数据均不被破坏，才能进入真机实验。通用加载入口可与固件布局约定分开提交。
