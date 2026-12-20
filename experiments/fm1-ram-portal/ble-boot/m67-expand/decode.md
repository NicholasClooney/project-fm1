# M67 in-place expansion

The M61 full-lto body fits a forward bytewise expansion in private RAM.
This offline model still exceeds the packed slot by 1,729 bytes. It
establishes neither a working transfer nor a safe target implementation.

## Reproduce

Follow [M61 joint sizing](../m61-joint/link/README.md) through the full link.
Set joint to the scratch directory printed by joint.py. From the experiment run

```sh
python3 -B ble-boot/m67-expand/decode.py "$joint/full-lto/study.elf"
python3 -B -m unittest discover -s m67 -p test_decode.py
```

The CLI pins the reconstructed raw SHA-256, checks BSS and uses the
[M53 packer](../m53-boot/rf-study/pack.py) on raw bytes after offset 160.
The 17,417-byte stream including its six-byte header hashes to
`82a4d33dd133518f56793c0e5f645c62876892a50fa4d783e46f80d513edb8d5`.
All 20,128 output bytes matched. All 17,417 proper prefixes failed length
checks. Flipping bit 7 separately at offsets 0, 2, 4, 6 and 7 also failed.
CRC16 detects some corruption only. The offline byte comparison uses the
known reference. No decoded bytes are executed or exported.

## Lifetimes

Half-open byte offsets from 0x01c02000 within 29,696 bytes. The modeled
split prefix costs 424 bytes. Moving the upper part assumes relocation
and a way to arrange the stream before expansion, both unproven.

| Range | Use |
|---|---|
| [0,160) | Keep startup and identity |
| [160,20288) | Write expanded body forward |
| [12015,29432) | Read packed stream forward, release consumed bytes |
| [29432,29696) | Keep wrapper 44, decoder 216 and result 4 |
| [20288,21944) | Initialize BSS only after successful verification |

Cache all three header fields first. M53 unpack.c assumes disjoint spans
and rereads CRC at the end, when this layout has destroyed the header.
Read token and distance before copying matches. Read each literal before
its store. Check distance against produced bytes, copy matches forward
and check every store strictly below the next unread address. On failure
discard partial output. There is no rollback of consumed source.

With u stream bytes consumed and w body bytes written, the remaining
gap is 11,855 + u − w. The minimum after a store with unread bytes
was **9,145**. Including EOF it was **9,144**. A synthetic match followed
by a literal passes with zero gap and fails with one byte less space.
After BSS, **7,488** bytes remain below the upper reservation. Each extra
resident byte shifts the stream down one byte and reduces both margins
by one for this fixed stream. Recheck any changed link or encoding.
The packed size is still 17,841 against 16,112. No credit for staging,
stacks, updater or other reserved memory. Target code growth, alignment,
stack depth, cache synchronization and handoff remain unverified.
