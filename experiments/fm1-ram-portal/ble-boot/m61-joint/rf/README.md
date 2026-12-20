# Group 10 offline sizing

The M48 SDK's RAPP program exactly accounts for the omitted count.
This is a reconstruction hypothesis. No ordered V15 boot-2 trace of the
missing interval was available to establish identity.

## Evidence

Sleep3 docs/bt/BLE-HW-FACTS.md §16.1 gives **539 reads in group 10**.
Its §16.2 measurement-loop interpretation was an inference. The pinned
[M59](../../m59-rf/) program already has 18 explicit D reads there,
six packed-field updates and twelve high/low reads. Its only skip is
8F D1 0D at byte 4639, after the reload and before group 11.
The supplied ble-traces/v15-boot-ble-mmio.txt covers first boot only.

RF-CALIBRATION.md §7 identifies a constant TX table, likely Wi-Fi PA
predistortion. Checked against [M48](../../../docs/research/alternate-rf.md)
wl_rf_common.a, wf_cfr_init.c.o, LLVM IR for rapp_init, rapp_ram_init
and their helpers. Each of 128 rows disables write, sets the address,
loads nine bits and enables write. Preserve the read of D[92] **before**
writing D[94]. The 128 values are all 256–511 so store only low bytes.
Set threshold then power for 11gn, 11b and BPSK, including BPSK's extra
D[92] read before writing D[91]. Control transitions from 0 to 2.

| D operations | Reads | Writes |
|---|---:|---:|
| Control | 2 | 2 |
| RAM | 512 | 640 |
| Threshold | 4 | 7 |
| Power | 3 | 9 |
| Total | 521 | 658 |

M59 window semantics take three BBP commands per operation, giving
3,537 commands. 521 + 18 = 539. Neither count proves the table values,
ordering on V15, board compatibility or necessity for BLE.

## Reproduce

From the experiment with M59's environment and M48's pinned archive run

```sh
python3 -B ble-boot/m61-joint/rf/check.py "$base" "$TOOLCHAIN" "$archive"
```

The script reruns M59, reads SDK IR as data and derives the low-byte
table in ignored scratch only. Keep all derivatives local with the SDK
notices (JieLi, Apache-2.0). It inserts rapp at the single skip in a
temporary M59 translation unit. Only native mocks run. The reference
uses the original program plus a separately transcribed register script
with full words and literal masks. Both share the SDK data, M59 transport
and plant. Across twelve cases UBSan/bounds builds matched 2,704,248
ordered request tuples. Successful runs grew from 365,336 to 376,989
requests (3 per BBP command plus two per read). The added fault holds
busy for 32 polls after address 127, checks no SPI upload, one quiet
attempt and terminal rejection of restart.

Use the printed m61_rf.o with section GC and root

```c
int m61_rf(unsigned start, const unsigned char *const rec[]);
```

Start 1 takes M59's three trusted synthetic records (2, 7, 20 bytes
minimum), stop 0 takes null. Returns 0 on mock success and -1 on failure.
The unused M53 probe is renamed m61_rf_unused_probe for joint links.
The private volatile mailbox has no target responder.

PI32v2 r3 -Oz raw 11,535 B (5,676 text + 5,859 constants), +484 over
M59. One padding byte and 1,136 B BSS give 12,672 static. Packed 9,425
(+461) includes M53's 216-byte decoder and stream header, host roundtrip
checked at 01C05000. Packed live 22,097 excluding gap. Excludes stack,
caller, startup, actual transport, clocks/timing validation, VM, drift,
IRQ, DMA, protocol, staging and independent shutdown evidence. All M59
limitations still apply. No hardware access, startup or loadable product.
