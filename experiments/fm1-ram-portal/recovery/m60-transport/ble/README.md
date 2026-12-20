# M60 A · bounded BLE writes

Offline only. Fewer ATT responses save reply bytes but the M53 scheduler
still takes one connection event per data packet. No measured speedup.
The sizing ELF lacks startup and must never be loaded.

From the experiment directory with PI32v2 LLVM 23.1.8 (580601ce):

```sh
export TOOLCHAIN=/absolute/path/to/llvm/bin
sh ble-boot/m53-boot/protocol/test.sh
sh ble-boot/m53-boot/protocol/size.sh
sh ble-boot/m53-boot/rf-study/test.sh
sh ble-boot/m53-boot/staging/test.sh
sh recovery/m60-transport/ble/test.sh
```

The last script applies window.patch to a scratch copy of M53, substitutes
the synthetic central scenarios in M57 and pins the new protocol hash.
Inspect scratch/m60/ble.* for sources and run.* for ELF, maps, frames and
fixtures. Host clang runs UBSan/bounds and both packed round trips.

## Model for a 90,112 B synthetic APP1

ATT MTU 23, handle 3, 29 B LL PDU including 2 B header, 4 B L2CAP,
3 B ATT, little-endian u32 offset and exactly 16 B data. One outstanding
128 B window. Send seven Write Commands (0x52) then one data-bearing
Write Request (0x12). Wait for Write Response before advancing. The next
central packet can acknowledge it via NESN. Responses confirm staging only.

| Lossless model | M57 | A |
|---|---:|---:|
| Commands | 0 | 4928 |
| Requests with same-event response | 5632 | 704 |
| Extra events for checkpoints | 0 | 0 |
| Events including final empty peer ACK | 5633 | 5633 |
| Peripheral PDU bytes during data events | 39424 | 14784 |

Replies cost 7 B per request and 2 B per command (empty LL ACK), excluding
PHY overhead. If a host needs one additional idle event per response,
budget 704 such events including final ACK for A (6336 total), versus
5632 for M57 (11264 total). This sensitivity case is hypothetical.
No setup, discovery, teardown, retries or RF timing in these counts.

Only contiguous slots advance. Commands cannot fill the checkpoint slot.
Unacknowledged LL TX stalls input. A gap gives ATT error 0x80 at checkpoint.
Replay that window up to twice then abort. Exact committed prefixes of
the active window and the last checkpoint at its boundary are idempotent.
Conflicting active commands abort, conflicting requests return error.
Stale or out-of-range commands are ignored. The central must retain a
stable source and distinguish a missing LL ACK (retransmit) from an ATT
error. M57's global operation budget and supervision timeout still apply.
Disconnect invalidates the epoch without erasure or resume.

Tests inject a missing command above 64 KiB, exhausted retries, blocked
checkpoint bypass, lost NESN, conflicts, stale and wrapping offsets,
timeout, changed body with repaired CRC and mutation after validation.
M57 checks the synthetic SHA-256 pin twice and records a spy only.

## Real r3 -Oz links, bytes

| run root | Raw | Packed | Pad | BSS | Raw static | Stack bound |
|---|---:|---:|---:|---:|---:|---:|
| [M57](../../../ble-boot/m53-boot/staging/) | 4137 | 4149 | 3 | 140 | 4280 | 548 |
| A | 4261 | 4255 | 3 | 140 | 4404 | 548 |

Raw +124, packed +106 (4039 stream + 216 decoder). Packed live static
8659 including expansion, excluding placement gap. Raw SHA-256
`320df18d958cafc288160ab8915e4e6277c313d7e20ba9eab09f7eaf1d07eab4`.
Separate 90112 B NOLOAD stage, 44 B Event and up to 29 B caller input.
No extra receiver queue. Same synchronous stack assumptions as M57.
No target execution, caller stack, startup, boot, RF, interrupts, DMA,
phone or placement proof. M59 (529fb31) RF remains open. Neither link
fits 4096 B and no integrated 16 KiB fit is established.
