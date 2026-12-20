# M73 single-connection PLAY measurement

Compare the fused bridge with M71 using the same calibrated M66 Both
object, PI32v2 LTO and checked in-place expansion. Offline only.
Keep the FM-1 off. Never load the outputs.

In a fresh isolated worktree without m71, extract the reference once
from the repo root. Leave it untracked.

```sh
git archive 0b4b6e2 experiments/fm1-ram-portal/m71 | tar xf -
```

From fm1-ram-portal run `sh ble-boot/m73-fused/test.sh` for the host comparison or
`sh ble-boot/m73-fused/run.sh` for tests and both links. Use Python 3.9+, host clang
and the [M61 local inputs](../m61-joint/rf/README.md). Override TOOLCHAIN
(PI32v2 LLVM 23.1.8 bin), SLEEP3_BASE and M48_ARCHIVE as needed.
Logs, maps and binaries stay in scratch. See the
[measurement report](../../docs/research/fused-play-image.md) for limits.
