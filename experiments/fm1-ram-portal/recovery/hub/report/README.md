# FM-1 · 64 KiB 兼容性初筛
目录来自 https://thefirmwarehub.com/catalog.json，快照 2026-12-20 12:17 UTC。仅 firmwares 中的 FM-1 条目，原厂 stock 独立条目、其他设备、本地 Tidepool Sleep 3 不计入。安装量缺失留空，按已有累计值降序，同值按目录顺序。
530 条已核验包 SHA-256、包头与目录 CRC、flash.bin 成员 CRC，解析应用目录。529 个不同包，felucca8 与 argo 共用。504 条 VM 为 [0x93000,0xE9000)，Top 10 都属于这一类。镜像长度反映包内容，不能用作空闲空间或实际擦写范围。CSV 区间终点含在内。cache.json 的表记录为原始 [地址,长度]，其中 app.bin 等文件为相对地址，app_area_head 地址是执行入口。采用 m-bootloader tools/fwsc.py 和 fm1-base tools/fm1pkg_make.py 的格式例程。
只深查 Top 10 的部分源码。按仓库发布提交或标签定位，各行有固定提交链接。JIANT 无发布标签，取 HEAD，仅读取了部分归档中存储源码，结论限于该快照。未逐个重编证明源包一致。其余条目未做运行时判断。不能把 4/10 外推到 530 项。
候选 [0xC2000,0xD2000) 是 16 个连续扇区，四个项目的已查映射未重叠。相比原候选 [0xB9000,0xC9000)，避开了 Mutable Dreams 和 FMini-1 的已查写入范围。本地 Sleep 3 的对象止于 0xB9000，下一对始于 0xDC000。检查只针对这个候选，不排除其他位置。此段仍属 VM，旧 MB 擦除用户数据、旧固件遗留、更新器和迁移都可能破坏它。无一通过安全认证，勿据此写入。64 KiB 为假设预算。
运行 python3 delta.py（依赖 curl）或 python3 delta.py catalog.json，只比较目录与缓存，输出变化及新哈希。不下载固件、不改缓存。新哈希仍要解析与审查；不变哈希仅复用包数据，不能替代对设备、启动器、切换路径的检查。

[88 / 52 KiB 本地汇总](placement.md) 复用既有分区和源码窗口，未知版本不支持。
