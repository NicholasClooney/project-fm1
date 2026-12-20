# M67 phase accounting

**BLOCK.** In-place expansion can remove the private RAM deficit in a host
model. This leaves the slot, actual startup, stack peaks and DMA isolation
unproved. Run `python3 -B ble-boot/m67-expand/test_phase.py` and `python3 -B ble-boot/m67-expand/phase.py`
from the experiment. The latter deliberately exits 1 on BLOCK. Neither
command opens a device or consumes an image.

## Frozen baseline

Use [M61 full-lto](../m61-joint/link/README.md). Count the first 160 bytes
once. The packed estimate is 160 + 44 + 216 + 4 + 17,417 = 17,841 B,
1,729 over the 16,112 B inner slot. Keeping that entire source live costs
17,841 + (20,288 − 160) + 1,656 = 39,625 B in 29,696 B. Deficit 9,929 B.
Even deferring BSS leaves 8,273 B missing. The original prefix would also
overwrite its own instructions and reread the overwritten CRC field.

Offsets below are hexadecimal from 01C00000, ends exclusive. Every row
reserves SSP [9400,9800) and SP [9800,A800) outside [2000,9400).
No credit from vectors, updater, aliases, reserved memory or the 90,112 B
NOLOAD staging area. No bytes from that area enter any calculation.

## Conditional placement

For the [host decode](decode.md) charge the original 264 B at [92F8,9400)
even after EOF. Keep [2000,20A0) throughout. All margins are bytes inside
the private window, before external state or additional code.

| Phase | Other live memory | Free |
|---|---|---:|
| Decode entry | stream [4EEF,92F8), prefix result inside 264, expanded BSS dormant | 11855 |
| Decode | body grows from 20A0, stream shrinks toward 92F8 | ≥439 by format |
| EOF and CRC | complete body [20A0,6F40) | 9144 |
| Boot, local path or resident rescue | body and BSS [6F40,75B8) | 7488 |
| PLAY candidate (IO blocked) | retain above plus [75B8,7B9C) | 5980 |
| Hypothetical quarantine | retain all receive allocations | 5980 |

After saving the six header bytes, let u be unread input and r remaining
output. Each complete token uses at most two bytes per output byte. A
literal tail uses one per byte and a match tail none. Thus u ≤ 2r on
valid streams. After each store the gap is 9144 + r − u, at least
9144 − floor((17417 − 6)/2) = 439. The measured minimum with input
remaining is 9,145 B. The EOF gap is one byte smaller. Reject malformed
streams before a store can touch unread input. Never depend on this
valid-stream bound for malformed input. Retain the saved CRC through
verification. Zero expanded BSS only after successful consumption,
verification and safe transfer out of the prefix. A failure cannot fall
through to partial boot or assume rescue code survived.

## Target reservation and DMA gate

The [target link](target.md) fixes the upper boundary at 9200. Charge the
full 512 B through 9400. Text occupies [9200,9354), result BSS
[9354,9358), leaving 168 B pinned. Counting occupied segments gives
160 + 340 + 4 + 17,417 = 17,921 B, **1,809 B over slot**. A contiguous
ROM load at 2000 would end at 6601, missing both high placements. No
scatter loader or relocation is established. Assume external placement
only. The linked startup clears the result, calls the decoder and loops.
Its static SP frames total 52 B (4 + 36 + 12), leaving 4,044 B nominal.
SSP consumption remains unknown. Later phases below are conditional.

Moving the same stream to [4DF7,9200) reduces each host margin by 248 B.
Entry leaves 11,607 B. The valid-stream bound becomes 191 B. Translating
the fixed trace gives 8,897 B before EOF and 8,896 B at EOF. After expanded
BSS initialization 7,240 B remain.

**Reject both pinned layouts at DMA submission.** The geometric remainder
after adding a window is 5,732 B for target and 5,980 B for host. But
[M61 IO](../m61-joint/io/io.c) needs the window above *all* live allocations.
Even the first high instruction at 9200 exceeds the last possible window
base 8E1C. A hole below live_end cannot satisfy this contract.

Only after proving that control, return addresses, data references and
failure paths no longer depend on the upper allocation could live_end
fall to 75B8. That leaves 7,752 B before the window and 6,244 B through
receive, shutdown and quarantine. These figures assume no other private
allocations. Recompute live_end and move the window up for any additional
state. No such transition is demonstrated.

## Lifetime gates

- ROM entry and decode need bounded ROM state and interrupt usage. The
  M61 prefix's 44 B static frame sum covers only its own model. Its
  startup clears prefix state and calls a stand-in. The joint startup
  clears expanded BSS before calling boot. Running it early destroys
  input. Require a proven load map, safe relocation, code visibility,
  descriptor preservation, stack transition and failure path.
- Boot through receive and shutdown retain both stacks, 1,024 and 4,096 B.
  M53 boot's 384 B and M61 full-mock's 2,096 B static sums give no peak
  bound for full-lto, nested calls, callbacks or exceptions. Stack slack
  is unknown at every phase. Keep rescue and [NOR targets](../m53-boot/boot/nor.c)
  live on return and timeout. Local and PLAY are alternate paths. No
  transition from a failed local DMA to PLAY is assumed.
- [One-link IO](../m61-joint/io/README.md) requires an aligned base at or above
  live_end and at most 8E1C. Pin all 1,508 B before submit. Keep the
  window through completion, visibility, stop and independent idle.
  External callback state, packet storage, drivers, guards and monitoring
  still need a joint map. No proven whole-system worst-case margin.
- [Shutdown](../m61-joint/shutdown/README.md) requires ordered input and
  scheduling stop, masking, both cores idle, independent bus idle, RF and
  synthesizer off, pending clear and a later bounded drain observation
  under continuous coverage before restore. A late beat, lost coverage,
  reset or deadline at tick 500 closes the session. Mode 5 leaves the
  synthesizer on. No release credit even at the synthetic spy endpoint.
