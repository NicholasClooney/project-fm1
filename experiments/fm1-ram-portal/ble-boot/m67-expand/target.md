# Offline PI32v2 in-place decoder

**Blocked by 1,809 B.** The M61 full-lto body expands in a host array with
overlapping input and output. The separately linked decoder fits private
RAM under the placement assumptions below. No target execution or transfer.

## Reproduce

Follow [M61 joint](../m61-joint/link/README.md) through joint.py with the RF
object. From the experiment set D to its printed scratch directory (parent
of full-lto), using the same LLVM 23.1.8-1 bin directory.

    python3 -B ble-boot/m67-expand/target.py "$TOOLCHAIN" "$D"

The script pins the 20,128-byte body SHA-256, repacks it with M53, links
startup.S and target.c at r3 -Oz, checks allocated sections, undefined
symbols and disassembly, and sums static .su rows. Only host clang code
runs. The host checks byte equality, guards, all short lengths, sampled
corruption and CRC-repaired malformed streams including a run that would
overwrite unread input. See scratch output for ELF and disassembly.

## Placement and cost

Offsets from 0x01c00000, half-open. Assume external placement of startup
[2000,20a0), stream [4df7,9200) and decoder [9200,9354) before entry.
The 512-byte high reservation includes four result bytes at 9354 and
168 unused bytes below 9400. Output [20a0,6f40) preserves M61 body
addresses. The original 1,656 B BSS [6f40,75b8) overlaps the stream
and must stay untouched until success. Startup clears only the result.
The replacement startup calls the decoder and loops on return.

| Bytes | M61 prefix | M67 prefix |
|---|---:|---:|
| Startup including holes |160|160|
| Wrapper and decoder including alignment |260|340|
| Result BSS charged to slot |4|4|
| Total |424|504|
| Static frame sum |44|52|
| With 17,417 B stream |17841|17921|

Increment +80 B replaces the separate M61 prefix. Slot 16,112 already
excludes the outer wrapper. Count only occupied segments, excluding
transport, placement code and gaps. Even dropping result BSS from storage
leaves 1,805 B excess. Decoder frames boot 4, expand 36, checksum 12,
half 0 leave 4,044 B nominally on the 4 KiB main stack. No interrupt,
system stack or full-lto runtime bound follows.

## Safety limits

Assume exclusive stable RAM and the exact supplied extent. The wrapper
assumes complete placement, with no transport length evidence. Header
and input CRC are checked before writes. The output cursor never passes
the unread cursor. A literal reads before writing and advances both.
A match consumes both fields, verifies history distance and checks its
whole run against the new gap. Both paths check remaining output first.
Exact output length and pinned output CRC are required. CRC16s detect
accidental changes with collisions possible. They provide no authentication.
Discard partial output on failure and reload input before retrying.

No BSS initialization for the body, cache synchronization, hardware,
vector changes, updater or staging space, handoff or execution of decoded
bytes. The high placement is a sizing assumption only.
