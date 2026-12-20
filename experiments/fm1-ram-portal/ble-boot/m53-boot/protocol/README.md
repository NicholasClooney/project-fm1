# M53 isolated protocol study

Synthetic central checks pass. A Write Response means only that bytes are staged. This study is outside the boot link and provides no trust, execution or hardware evidence.

## PI32v2 link measurement

From this experiment run `TOOLCHAIN=/path/to/llvm/bin sh ble-boot/m53-boot/protocol/size.sh`.
PI32v2 clang 23.1.8 (580601ce), r3 -Oz, no LTO. The sizing ELF starts at
0x1c02000 solely for comparison. It has no startup and must never be loaded.
The 3,904 B boot stays separate. No combined fit or radio claim.

| Map contribution | Bytes |
|---|---:|
| link.o code | 2,288 |
| runtime.o byte copy, fill and compare | 58 |
| probe.o event dispatcher | 152 |
| Total text | 2,498 |
| Read-only constants | 117 |
| Initialized writable data | 0 |
| Raw binary | 2,615 |
| Alignment before BSS (outside binary) | 1 |
| BSS, one Link at 0x1c02a38 | 112 |

Raw SHA-256 `6ae41507e34b5fec54881955bb210326da42ed11a32bb4c4dad5f8033c15a704`.
Inspect `scratch/m53/protocol/{link.map,asm,*.su,*.d,probe.elf}`.
Only compiler headers and local sources, no archives or undefined symbols.
The GC root step takes runtime event, clock, packet or stage pointer, length
and connection parameters. All seven APIs survive as calls or tail jumps.
The caller observes state directly. The r3 cursor load and add at 0x1c026fc
and 0x1c0270e use whole words at Link+8.

TX 29 and reassembly 27 are inside BSS. The 27-byte reply temporary is
inside receive's frame. From static frame reports and disassembly the
synchronous upper bound is 188 B (step 48 + receive 120 + send_pdu 16 +
memcpy 4). This assumes one call at a time, no interrupts or recursion.
Caller stack including incoming arguments, input PDU up to 29 B, exclusive
16–131072 B stage, DMA, scheduling and RF storage are outside this count.
No target execution, stack watermark, timing or ownership evidence.

## Host checks

Run `sh ble-boot/m53-boot/protocol/test.sh`. Apple clang 17 arm64 passed -O2 and -O1
UBSan/bounds with libc and renamed local helpers against the same assertions.
Host Link is 120 B. Entry tests replace a maximum stage with a different
16-byte range and reject offset 65536. Central tests also retry and conflict
at 65536, reject a low-half alias and overrun, then shrink after maximum.

ASan remains unresolved. The arm64 empty control timed out at 10 s, the
protocol outside the sandbox at 30 s and the following retry at 45 s after
the libc interceptors message. The translated x86_64 attempt hit SIGILL.
No ASan pass or attribution to the protocol.

```sh
ASAN_OPTIONS=detect_leaks=0:detect_stack_use_after_return=0:verbosity=1 ASAN=1 sh ble-boot/m53-boot/protocol/test.sh
```

| Synthetic bytes compared | Successful sequential writes |
|---:|---:|
| 16 | 1 |
| 65,537 | 4,097 |
| 90,112 | 5,632 |
| 131,072 | 8,192 |
| 17 | 2 |

Each run checked the two guard bytes and rejection past the end. Other assertions cover discovery, MTU, control, signaling, pairing refusal, fragments, busy TX, lost ACK, duplicate and conflicting writes, gaps, stale and wrapping offsets, termination, timeout and session invalidation.

## Model and assumptions

Original C subset using Bluetooth Core Vol 6 Part B (legacy advertising and CSA #1), Vol 3 Parts A, F, G and H (fixed channels, ATT, GATT and SMP). Address and UUIDs are synthetic. The caller starts a fresh session with advertise, supplies a matched scan request or decoded connection parameters, then ticks each event and passes at most one CRC-accepted data-channel PDU including its two-byte header. Time is injected in 1.25 ms units, latency zero. TX bytes stay busy until tx_done. A missed ACK retains the payload and applies backpressure. Disconnect or malformed framing invalidates the session without erasing the external buffer. Restart only after retiring old events and TX.

One 27-byte L2CAP frame including header, ATT MTU 23, service/declaration/value handles 1/2/3. Write Request carries a little-endian u32 offset and 1–16 bytes. Caller supplies a stable, exclusive staging range. Only an exact last chunk may repeat. Invalid chunks leave the cursor unchanged. Commands are ignored. Feature exchange advertises no optional features. Unsupported requests use unknown control response or channel refusal. No general procedure negotiation, encryption, notifications or pairing.

The model assumes ordered radio delivery, correct event routing and monotonic time. No PHY, window accuracy, packet loss rates, phone interoperability, DMA, reset, throughput, image verification or handoff is demonstrated.
