# M71 joint PLAY image

**Blocked by storage.** Both mixed LTO needs 19,833 B in the 16,112 B
inner slot. Even its stream alone exceeds the slot by 3,185 B.
In-place expansion passes on the host. The receive layout has 4,104 B
left under the assumptions below. Keep the FM-1 off. Never load these ELFs.

## Reproduce

Run `sh ble-boot/m71-play/run.sh` from fm1-ram-portal with host clang, Python 3.9+
and the [local RF inputs](../m61-joint/rf/README.md). Set TOOLCHAIN to the
PI32v2 LLVM 23.1.8 bin directory, SLEEP3_BASE to the base directory and
M48_ARCHIVE to wl_rf_common.a if outside the M66 caches.
`sh ble-boot/m71-play/test.sh` runs the host regressions alone. Logs, ELFs, maps,
disassembly and specialized sources stay in scratch. A passing audit
does not mean the device fits.

Base aef4ea8 includes [M66](../m66-joint/README.md) and [M67](../m67-expand/README.md).
Use [M68](../m68-peripheral/README.md) at abd000f. If absent, in a fresh isolated
worktree at the repo root run
`git archive abd000f experiments/fm1-ram-portal/m68 | tar xf -` once.
Leave these inputs untracked.

## What was linked

Both M66 drivers rebuild the original RF variants and controls. The
M61 mixed LTO control is 20,288 raw, 17,841 packed with the old prefix
and 17,921 with M67. M66 Both alone packs to 17,708. The unchanged M68
mixed link reproduces 22,260 raw, 1,836 BSS and 19,343 stream plus 424
prefix. These controls use different roots or decoders.

[PLAY](full.c) adds a synthetic mailbox to M68. The M61 commands remain
available. Each new dispatch starts, steps or stops the bridge. The
direct-call audit walks from normal through body boot to all three bridge
entries, RF (or its calibration helpers), run, step and SHA. SPI, polling
and DMA are retained as IO roots. M66 checks 2,704,248 RF requests against
the reference including calibration and failure paths. Cross-RF uses the
same source as its native control with default or inhibited RF inlining.

[The driver](measure.py) rebuilds each body and links a matching M67
prefix at fixed addresses. The low stub calls the high decoder, which
checks the stream and body, clears body BSS only on success and returns
the descriptor to the stub. Failure parks. The stub jumps to the actual
body boot address checked against disassembly. This replaces the original
160 B startup. No return into high code is needed. The host checks the
exact stream with M67 Python and C, including guards, truncation,
corruption, CRC-repaired malformed tokens and unread collision.
[Host handoff](check.c) also checks descriptor, BSS and four DMA slots.
[The virtual central](dispatch.h) repeats M68 through the mailbox with
90,112 B, retries, timeout, wrap, restart and terminal rejection through
the validation spy. These are separate host tests. The synthetic caller
supplies IO, packets and repeated dispatches. No target event loop,
physical transfer, executable payload or hardware timing is demonstrated.

## PI32v2 r3 -Oz results

Bytes sorted by packed size. Stream includes the six-byte header. Prefix
includes startup holes, aligned code and four result bytes. Packed counts
occupied segments only. Gap is the smallest distance to still unread
input during this exact expansion. RX includes 1,876 B BSS and 1,508 B DMA.

| RF / build | Raw | Stream | Prefix | Packed | Over | Gap | RX |
|---|---:|---:|---:|---:|---:|---:|---:|
| Both LTO | 22208 | 19297 | 536 | 19833 | 3721 | 6977 | 25592 |
| Cross noinline LTO | 22228 | 19321 | 536 | 19857 | 3745 | 6955 | 25612 |
| Scaled LTO | 22284 | 19356 | 536 | 19892 | 3780 | 6901 | 25668 |
| Shared LTO | 22292 | 19383 | 536 | 19919 | 3807 | 6893 | 25676 |
| M61 LTO | 22368 | 19436 | 536 | 19972 | 3860 | 6817 | 25752 |
| Cross default LTO | 22552 | 19626 | 536 | 20162 | 4050 | 6631 | 25936 |
| Both mock | 22612 | 19651 | 532 | 20183 | 4071 | 6571 | 25996 |
| Scaled mock | 22688 | 19706 | 532 | 20238 | 4126 | 6495 | 26072 |
| Shared mock | 22696 | 19732 | 536 | 20268 | 4156 | 6487 | 26080 |
| Indexed LTO | 21736 | 19738 | 536 | 20274 | 4162 | 7449 | 25120 |
| M61 mock | 22772 | 19784 | 532 | 20316 | 4204 | 6411 | 26156 |
| Indexed mock | 22140 | 20091 | 536 | 20627 | 4515 | 7043 | 25524 |

## Both LTO lifetimes

Expanded startup plus body SHA-256
`799a0d2a2f5bd979c9cef3f42042793257fda51ea0a651577b59b70a3e1f69cb`.
Offsets below are hexadecimal from 01C00000, ends exclusive. Assume
placement of startup [2000,20A0), stream [469F,9200) and high code
[9200,9374) before entry. Charge all 512 B through 9400 while decoding,
including result [9374,9378). The 136 B remaining there cannot be spent
elsewhere. The packed total is 160 + 372 + 4 + 19,297. The slot excludes
the outer wrapper. Placement code and transport are unpriced.

| Phase | Private bytes charged | Free of 29,696 |
|---|---:|---:|
| Entry with full stream and high reservation | 19969 | 9727 |
| Body CRC at EOF, high still live | 22720 | 6976 |
| BSS clear and decoder return | 24596 | 5100 |
| Boot, local or rescue after retirement | 24084 | 5612 |
| PLAY receive, stop, drain and quarantine | 25592 | 4104 |

During expansion output [20A0,76C0) grows over consumed input. The gap
check is per write. Entry and EOF are snapshots. BSS [76C0,7E14) aliases
the source until successful decode. Pinned high code fails the IO
live-end check. Only after retirement can DMA use [7E14,83F8), held
through shutdown with no early reuse. External staging is a separate
90,112 B NOBITS [30000,46000) with no private credit or proven ownership.

SSP [9400,9800) and SP [9800,A800) reserve 1,024 and 4,096 B beyond
private RAM. Decoder static frames sum to 60 B. Both mock reports
2,460 B for the body. Neither proves LTO peak, interrupts or callback
depth. The table gives static requirements under assumed placement.
Caller packets, callback state, guards, driver and monitoring costs,
cache visibility, independent DMA idle and real shutdown remain open.
No verified peak or hardware handoff follows.
