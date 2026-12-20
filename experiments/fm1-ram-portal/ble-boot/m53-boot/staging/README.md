# M57 synthetic APP1 receiver

The original M53 protocol plus bounded staging exceeds 4096 bytes alone,
by 41 raw or 53 packed. Radio integration stays blocked. These sizing ELFs
have no startup. Never load them. No hardware access or execution of staged bytes.

From the experiment with PI32v2 LLVM 23.1.8 (580601ce), host clang and Python 3:

```sh
export TOOLCHAIN=/absolute/path/to/llvm/bin
sh ble-boot/m53-boot/protocol/test.sh
sh ble-boot/m53-boot/protocol/size.sh
sh ble-boot/m53-boot/rf-study/test.sh
sh ble-boot/m53-boot/staging/test.sh
```

Inspect the printed scratch/m57/run.* directory for maps, dependencies,
stack reports, disassembly, flat bytes, streams and synthetic fixtures.
The host runs UBSan and bounds checks. An optional separate Apple ASan
attempt stalled in shadow memory initialization before main.

## Same r3 -Oz links, bytes

| GC root | Raw | Stream | Packed | Pad before BSS | BSS | Static RAM raw | Stack bound |
|---|---:|---:|---:|---:|---:|---:|---:|
| step | 2615 | 2445 | 2661 | 1 | 112 | 2728 | 188 |
| run → step | 4137 | 3933 | 4149 | 3 | 140 | 4280 | 548 |

The [protocol](../protocol/) baseline matches byte for byte. Full raw adds
1522 bytes (total 3724 text + 413 constants). Full packed adds 1488.
Full raw SHA-256 is 71f7d7254dc0583e30a9bd93c4c67666e96a26bd2a7f3923cf05a158717884bc.
Raw links start at 01C02000. Packed charges the [same decoder](../rf-study/unpack.c)
at 01C02000 (216 bytes, zero alignment padding, 40 stack) plus each entire
stream with six-byte header. Both decode and compare on the host against
independent links at 01C04000. Packed live static RAM is 5389 or 8429
including expanded storage and BSS, excluding the gap. No extra decoder
scratch beyond stack and destination. No boot, wrapper to start decoding,
BSS initialization, RF or integrated placement credit.

Stack bounds sum static frames along reachable disassembly edges including
tail jumps, synchronous and nonrecursive. Full peak is run 192 + sha256_final
20 + sha256_transform 336. Hash context, output and schedule use stack.
TX and reassembly are inside Link. Caller scratch is up to 29 input bytes
in both cases plus a 44-byte Event in full, excluding caller stack.
Separate payload in both scenarios is 90112 bytes, caller-owned in baseline
and NOLOAD [01C30000,01C46000) in full. No second image or heap.

## Test boundary

One synthetic epoch per reset. BEGIN pins length. The original LL/ATT handles
5632 sequential writes, exact retries and rejection of changed ATT retries
without altering staged bytes. A Write Response only acknowledges staging.
The event budget (360448 protocol operations after BEGIN) bounds retries.
A synthetic empty peer packet acknowledges the last Write Response.
Shutdown uses a separate monotonic tick from zero under 500, ordered positive
confirmations and no retries. Abort invalidates access without erasing RAM.
Validate APP1 magic, board and format 1, CRC16 and whole-file SHA-256 twice,
including after synthetic sync. The spy records byte-zero address and 60 MHz
then closes permanently. No jump. Tests include mutations above 64 KiB
with recomputed CRC, post-check corruption and missing shutdown evidence.

The pin is only for a deterministic Python hashlib fixture. sha256.inc adapts
Brad Conte's public-domain [test reference](https://github.com/B-Con/crypto-algorithms/blob/master/sha256.c)
(source SHA-256 4cbc93d30c28cee2a056d6f52cbce6e66ff9450f1d712ee4f59761b9b4486fad).
Local headers/types replace hosted includes and the high byte is widened
before shifting. This reference has no production security assurance.
No approved pin or provisioning, version binding, rollback protection,
signature verifier, real runtime map validation, reset/rescue implementation,
immutable storage, hardware teardown, timing or concurrency proof is priced.
The [Python model](../rf-study/stage.py) retains the synthetic runtime span
tests. See the [integration gates](../../../docs/development/independent-boot-plan.md).
