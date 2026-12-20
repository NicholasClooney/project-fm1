# M78 真机测试步骤（RAM only，不刷写）

只用 `m-flasher run-ram` 把镜像放进 RAM，断电即消失。不擦、不写 flash，不跳进已安装的 app。
**当前镜像没有无线电后端**（仓库里没有物理 BLE 收发，见 [结果文档](../../docs/research/m78-minimal-boot.md)），所以本次只测「阶段 1」：ROM 能不能跑起这个镜像、屏幕驱动、stage 自己的 ATT 与 SHA-256 代码。BLE 广播和连接放在「阶段 2」，现在还不能测。

## 准备（电脑上，FM-1 保持关机）

在你自己的 checkout 的 `experiments/fm1-ram-portal` 里：

```sh
export TOOLCHAIN=<PI32v2 LLVM 23.1.8 的 bin 目录>
sh ble-boot/m78-minimal-boot/test.sh            # 主机测试，必须全部 OK
python3 -B ble-boot/m78-minimal-boot/build.py ram "$TOOLCHAIN"
python3 -B ble-boot/m78-minimal-boot/audit.py   # 必须全部 ok
shasum -a 256 scratch/m78/ram/m78-ram.bin
```

预期：镜像约 2,668 字节，链接在 0x01C30000。记下 sha256（构建输出里也会打印）。
镜像在 `scratch/m78/`，不要提交。

## 阶段 1：RAM 自检（现在可以做）

1. FM-1 进入 DOWNLOAD MODE（和你跑 M70 时一样）。
2. 运行（`m-flasher` 用 `/Applications/M-Flasher.app` 里的，或 `scratch/bin/m-flasher`）：

   ```sh
   m-flasher run-ram scratch/m78/ram/m78-ram.bin --addr 0x01C30000
   ```

   命令不会确认跳转（程序不返回 ROM，USB 会掉，这不是错误）。
3. 等 2 到 5 秒（屏幕逐字节刷，比较慢）。

**预期屏幕**：黑底上从上到下 5 条色带，**全部绿色**：

| 色带（上到下） | 含义 | 绿 | 红 |
|---|---|---|---|
| 1 | 镜像被 ROM 启动，屏幕驱动正常 | 通过 | 不会出现红 |
| 2 | GATT 发现应答正确（MTU、服务、特征） | 通过 | ATT 代码错 |
| 3 | 1024 字节 stub 经 stage 自己的 ATT 写入全部被接受 | 通过 | 分发或偏移逻辑错 |
| 4 | SHA-256 与镜像内的 pin 一致 | **SHA ok** | **SHA fail** |
| 5 | 翻转一位后 SHA 被拒绝 | 通过（正确拒绝） | 校验形同虚设 |

4. 看完后长按电源关机（或断电再上电）。镜像不会留存。

## 出现这些情况就停

全黑、背光不亮、白屏、花屏、屏幕出现几秒后自己复位、USB 设备消失后又反复重连。不要重试，不要恢复，不要刷写，关机，把现象记下来。全黑也有可能只是 ROM 没有按预期调用入口，这本身就是有用的结果。

## 请回报

1. 镜像 sha256。
2. 5 条色带各自的颜色（或拍一张照），出现的时间。
3. 有没有异常：全黑、复位、USB 行为。
4. `m-flasher run-ram` 打印了什么（原样）。

## 阶段 2：BLE 广播、连接、接收（尚不能测）

要等无线电后端（参考 Sleep3 `ble_hw_wl82.c` 的 WL82 引擎驱动 + RF 启动）做完后再测。到那时 Mac 端的命令是：

```sh
uv run --script ble-boot/m78-minimal-boot/host/send.py          # 找 FM1-M78，连接，写 1024 字节
```

终端第一次用蓝牙需要在 macOS「隐私与安全性 > 蓝牙」里允许。屏幕预期同上（第 4 条绿 = SHA ok）。
现在运行它只会在 20 秒后报 `no device advertising 'FM1-M78'`，这是预期，不是故障。
