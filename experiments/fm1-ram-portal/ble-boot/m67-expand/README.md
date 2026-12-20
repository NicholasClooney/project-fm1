# M67 offline in-place expansion

**BLOCK.** Reusing consumed input removes the 9,929 B private RAM
deficit in the [M61 full-lto model](../m61-joint/link/README.md). Both layouts
still exceed the 16,112 B inner slot and block DMA while pinned. No device
transfer, target execution or handoff was tested. Keep the FM1 off.

## Two layouts for the same 17,417 B stream

Ranges are half-open hex offsets from 0x01c00000. Both keep startup
[2000,20A0) and expand 20,128 B forward into [20A0,6F40).

| Layout | Stream | High RAM reserved | Packed / excess (B) | Free after body BSS (B) |
|---|---|---|---:|---:|
| [Host trace with M61 costs](decode.md) | [4EEF,92F8) | [92F8,9400) | 17,841 / 1,729 | 7,488 |
| [Separate PI32v2 link](target.md) | [4DF7,9200) | [9200,9400) | 17,921 / 1,809 | 7,240 |

The target replaces the 424 B prefix with 504 B including startup and
four result bytes. Its 512 B high reservation pins 168 unused bytes.
Slot estimates exclude gaps and placement code. Both assume external
placement. A contiguous ROM load of 17,921 B from 2000 ends at 6601.
Neither ROM scatter loading nor safe relocation is established. The
linked startup loops after decode.

## Limits

- Save the header before overwriting it and guard unread input on every
  copy. The host trace matched the reference with at least 9,145 B left
  before EOF. CRC16 cannot authenticate input. Discard partial output
  and reload on failure. Delay body BSS [6F40,75B8) until verification
  and safe departure from the decoder.
- [Phase audit](phase.md) requires the 1,508 B DMA window above all live
  allocations, starting no later than 8E1C. Neither high reservation
  permits this. Releasing it would leave 6,244 B after the window only
  if all dependencies were gone and no other allocations were needed.
  Stack peaks, cache visibility, rescue and shutdown remain unproved.
  No space is borrowed from staging, vectors or the updater.

## Reproduce offline

From the experiment directory run the standalone checks. The phase
audit deliberately exits 1 on BLOCK.

```sh
python3 -B -m unittest discover -s m67
python3 -B ble-boot/m67-expand/phase.py
```

For the pinned trace and separate link, follow [M61 reproduction](../m61-joint/link/README.md)
through joint.py with the RF object. Set D to the printed joint directory
containing full-lto and keep TOOLCHAIN set to the LLVM 23.1.8-1 bin directory.

```sh
python3 -B ble-boot/m67-expand/decode.py "$D/full-lto/study.elf"
python3 -B ble-boot/m67-expand/target.py "$TOOLCHAIN" "$D"
```
