# M53 host protocol study

Synthetic central checks pass. A Write Response means only that bytes are staged. This study is outside the boot link and provides no trust, execution or hardware evidence.

## Reproduce and measured results

From the experiment run `sh m53/protocol/test.sh`. Apple clang 17.0.0 on arm64 macOS passed both -O2 and -O1 with UBSan and bounds checks. A separate AddressSanitizer attempt stalled during shadow memory initialization before main and was stopped. Host sizeof(Link) was 120 bytes, excluding caller storage and stack. No target size or timing measured.

| Synthetic bytes compared | Successful sequential writes |
|---:|---:|
| 16 | 1 |
| 65,537 | 4,097 |
| 90,112 | 5,632 |
| 131,072 | 8,192 |

Each run checked the two guard bytes and rejection past the end. Other assertions cover discovery, MTU, control, signaling, pairing refusal, fragments, busy TX, lost ACK, duplicate and conflicting writes, gaps, stale and wrapping offsets, termination, timeout and session invalidation.

## Model and assumptions

Original host C subset using Bluetooth Core Vol 6 Part B (legacy advertising and CSA #1), Vol 3 Parts A, F, G and H (fixed channels, ATT, GATT and SMP). Address and UUIDs are synthetic. The caller starts a fresh session with advertise, supplies a matched scan request or decoded connection parameters, then ticks each event and passes at most one CRC-accepted data-channel PDU including its two-byte header. Time is injected in 1.25 ms units, latency zero. TX bytes stay busy until tx_done. A missed ACK retains the payload and applies backpressure. Disconnect or malformed framing invalidates the session without erasing the external buffer. Restart only after retiring old events and TX.

One 27-byte L2CAP frame including header, ATT MTU 23, service/declaration/value handles 1/2/3. Write Request carries a little-endian u32 offset and 1–16 bytes. Caller supplies a stable, exclusive staging range. Only an exact last chunk may repeat. Invalid chunks leave the cursor unchanged. Commands are ignored. Feature exchange advertises no optional features. Unsupported requests use unknown control response or channel refusal. No general procedure negotiation, encryption, notifications or pairing.

The model assumes ordered radio delivery, correct event routing and monotonic time. No PHY, window accuracy, packet loss rates, phone interoperability, DMA, reset, throughput, image verification or handoff is demonstrated.
