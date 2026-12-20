# M60 B · BLE bootstrap to Wi-Fi UDP

The smallest **linked here** costs 45,332 B over BLE, or 30,210 B of raw
LZMA1 plus a decoder. Credit **0 B** against the 90,112 B Recovery.
The Wi-Fi sender must still supply all 90,112 B. These are isolated PI32v2
links and synthetic host checks only. Never load the outputs.

## Bytes on each leg

| Link | Raw | Writes at 16 B | LZMA1 | Writes | Stream + decoder | Writes | Low SRAM |
|---|---:|---:|---:|---:|---:|---:|---:|
| STA | 45332 | 2834 | 30210 | 1889 | 31266 | 1955 | 11320 |
| AP | 52376 | 3274 | 34973 | 2186 | 36029 | 2252 | 18852 |

Against [5632 writes](../../../ble-boot/m53-boot/protocol/) for raw Recovery, STA shifts
44,780 raw bytes off BLE. Charging the decoder on BLE saves 58,846 B
(STA) or 54,083 B (AP) against that same **raw** baseline. No matched
compressed Recovery sample. The decoder must already be trusted or
independently verified before use. Neither framing, manifests, provisioning,
association, retries nor shutdown are priced. No throughput claim.

The [radio-sizing](../../../ble-boot/sizing/radio/) own stack requires BLE startup,
trims, IRQ and polling even for Wi-Fi. Keep those plus Wi-Fi MAC, IP,
UDP, time and RAM init. Drop LCD, input, remote transfers, persistent
settings and the 200 KiB nibble stream. Use a synthetic open LAB join or
AP mode. AP still links station support. AP adds 7044 raw B, not an
independent patch. Disabling store and allowing unused BSP RAM functions
to be collected removes the flash routines (and unused clock routines).
Startup, clocks, provisioning and real vector installation remain unproven.

M54 at fa868a0 (rust-poc/phase35/README.md, separate history) links
79,400 B APP1 or 47,886 B LZMA1 with TCP, HTTP, QR and a CRC receipt.
It discards payloads. Those services can wait. Its 61,816 B slot slack
cannot hold a second 90,112 B image there. Neither its image nor these
standalone C links establish a common Recovery prefix. Similar RF and
network functions have different addresses, relocations, state and build
graphs. Only an explicitly frozen, independently verified resident segment
of R identical bytes would reduce Wi-Fi to 90112 − R. That requires a new
Recovery layout and ABI. No subtraction of symbol sizes or compressed deltas.

## Receive and trust boundary

The linked callback (126 B, cursor 4 B) stages 176 sequential datagrams
on port 37111. Each carries a LE16 block index and 512 bytes, with a LE16
next-index ACK. That adds 352 B each direction before UDP/IP. Only an
identical last block can repeat. The host checks every byte, guards,
duplicates, conflicts, gaps, lengths and high indices. No peer/session
binding, deadline, packet integrity beyond the stack, or commit semantics.
Restart from zero with fresh state on loss of session. Two required gates,
neither implemented by the sizing loop:

1. A trusted loader must pin role, version, board, addresses, lengths and
   digest for the bootstrap including any decoder and stream. Bound decoding,
   verify expanded bytes, retire BLE events, drain TX, mask IRQs, stop DMA
   and confirm radio idle before changing owners. Synchronize and recheck.
2. Independently authenticate the complete Recovery and runtime map.
   [M57](../../../ble-boot/m53-boot/staging/) models APP1, CRC16 and a synthetic SHA-256
   pin only. Stop both radios, drain and invalidate outstanding callbacks,
   DMA and IRQs, synchronize and recheck under exclusive ownership.
   Fail closed on timeout or mutation. No received bytes are executed.

M59 529fb31 still lacks closed RF initialization/calibration evidence.
The shared radio cannot be assumed to survive or safely switch between
M53 and this stack. No 16 KiB boot fit, coexistence or handoff claim.

## RAM model (half-open, hex)

The old 01C28000 origin crosses the 01C30000 stage by 12,564 / 19,608 B
at these sizes. Relink at 01C46000, ending 01C51114 / 01C52C98.
Low copies and BSS start 01C0A800, end 01C0D438 / 01C0F1A4,
including 32 B RAM code, 16 B data and Wi-Fi TX/RX objects 600/1036 B.
Reserve the linker stacks and guards 01C74000–01C7C000 and NOINIT
through 01C7C72C. Peak stack, DMA ownership and retained state unknown.

Model the separate 1056 B decoder at 01C20000 and 8270 B probability
table at 01C21000. BLE could stage the stream at 01C30000, then release
it after verification and decoding. Reuse [01C30000,01C46000) for UDP
only after that. The raw link can instead be staged directly at its high
address with a changed BLE destination. M57 fixes its destination and
APP1 format today. Recovery runtime can overwrite the bootstrap, stacks
and radio state even if file bytes fit. Final teardown and verification
need an independent surviving owner.

## Reproduce offline

From the experiment with Python 3.13, Pillow, host clang, M37 LLVM
23.1.8 and a clean local M45 fm1-base tree with BSP:

```sh
export TOOLCHAIN=/absolute/path/to/llvm/bin
export FM1B_OPEN_TC="$TOOLCHAIN" FM1B_TOOLCHAIN=open JIELI_TOOLCHAIN=open
sh ble-boot/m53-boot/protocol/test.sh
sh ble-boot/m53-boot/staging/test.sh
sh recovery/m60-transport/wifi/test.sh
python3 -B recovery/m60-transport/wifi/measure.py /absolute/path/to/base
```

Inspect scratch/m60 run directories, obj/symbols and bench/results.json.
The temporary radio-sizing runner uses unity_opt=z and packs initialized
bytes including gaps with raw LZMA1 extreme 9, 1 MiB dictionary,
lc/lp/pb 1/1/1. Its host C decoder compares every byte and rejects a
one-byte truncation. History uses the output buffer. Decoder stack and
wrapper excluded. Raw SHA-256 in STA, AP, decoder order:

```text
43b840e3aa7b26420dca4ac3a4d45a240a938769cb63d45674315628bbcbef88
4bc76a23d4a95bb450f9662ea981e9fad8f43dc8e9ec824ed9f246a67edc2fe7
3020e6a2bd71f806edf14738434bc3953e4967f8dbe764021b702f9c26a98d18
```
