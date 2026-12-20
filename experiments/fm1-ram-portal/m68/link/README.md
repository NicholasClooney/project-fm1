# Virtual central and joint link

Run the host test and reproduce the [size comparison](../README.md)
from the experiment directory. Only host tests execute.

```sh
sh m68/link/test.sh
sh m68/radio/test.sh
sh m61/io/test.sh
sh m53/protocol/test.sh
python3 -B m61/rf/check.py "$base" "$TOOLCHAIN" "$archive"
# Set d to its printed scratch directory with tables.h, m61_rf.o and m61_rf.su.
python3 -B m61/link/joint.py "$TOOLCHAIN" m53/staging "$d" --rf-object "$d/m61_rf.o"
python3 -B m68/link/measure.py "$TOOLCHAIN" "$d"
```

Use host clang, Python 3.9+ and PI32v2 LLVM 23.1.8 (580601ce) bin.
See [RF inputs](../../m61/rf/README.md). The measured RF object SHA-256 was
`833b0196fb5f475cf9d515f344594162804c8757cc3dc33e7898492a9c7812f6`.
The temporary M61 driver omits the M59 comparisons and substitutes
[full.c](full.c) for the full source, including the original PLAY dispatch
once. LL and radio compile separately. Both builds keep RF precompiled.
The [M61 audits](../../m61/link/README.md) check the ELF, map, disassembly,
roots and host decoder round trips. Budget failure does not fail the audit.

## Model boundary

The three bridge functions are additional linker roots. PLAY still performs
one synthetic M61 dispatch. The host drives the bridge separately, once per
fresh reset, with caller-owned packets and a synchronous trace callback.
The central and callback implementation are excluded from target sizes.

- `bridge_start` traces one SPI upload and uses M53 advertising data.
- `bridge_step` reads virtual microseconds, steps LL and logs the channel.
  LL owns the outer clock and sequence bits. M53 sees an ordered inner
  connection with fixed synthetic parameters. Each complete L2CAP frame
  becomes a TICK/RX/TX_DONE sequence. The ATT response waits for a later
  event. LL retains it through retries and only a peer ACK releases the
  inner response. Disconnect or trace failure invalidates the session.
- `bridge_stop` refuses undrained frames and passes synthetic evidence to
  M61 shutdown. Only the M57 spy records success. No received bytes execute.

[check.c](check.c) drives independent channel, clock and sequence counters,
MTU exchange, discovery, rejected offset, 5,632 writes, lost replies,
final ACK gating, timeout and trace failure. It checks staged bytes and
the spy after CRC and SHA validation. The RF mailbox remains separate.
No actual timer conversion, channel scheduling, packet PHY, DMA transport,
IRQ ownership, vector changes, flash writes or verified power-off.
Physical TX/RX stubs reject all calls and are excluded by section GC.
