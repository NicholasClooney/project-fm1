# M60 · delivering a 90,112 B Recovery

At one data packet per event with same-event replies, batching saves
**zero events**. A smaller BLE payload can help. For a separate Wi-Fi
bootstrap, budget **all 90,112 B again over Wi-Fi**. Whether that wins
depends on the BLE schedule and network setup time. All seconds below
are lossless scenarios. No device timing, radio tests or received code execution.

## Evidence

[A · BLE](ble/) uses seven commands then a data-bearing request, 16 B
per packet. Responses fall from 5632 to 704. The isolated PI32v2 r3 -Oz
receiver link grows from [M57](../../ble-boot/m53-boot/staging/) 4137 to 4261 B.
Its 140 B BSS and 548 B stack bound exclude the stage and caller.
The protocol only models one central packet per event and a fixed image.
Other lengths require a new authorized manifest, bounded final slot,
checkpoint and validation logic. Packet counts below assume that extension.

[B · Wi-Fi](wifi/) links the second layer independently at 01C46000
above the stage. LZMA1 columns charge a separate 1056 B decoder on BLE.
The probability table needs another 8270 B of RAM.

| Mode | Raw B | Raw packets | LZMA1 B | With decoder B | With decoder packets |
|---|---:|---:|---:|---:|---:|
| STA | 45332 | 2834 | 30210 | 31266 | 1955 |
| AP | 52376 | 3274 | 34973 | 36029 | 2252 |

B still depends on BLE radio startup, calibration and IRQs. M54 checks
CRC and discards the stream. Neither provides a verified reusable
Recovery segment. M59 (529fb31) leaves RF initialization open. Handoff,
authentication, memory ownership and integrated 16 KiB fit remain unproven.
The [v1 decision](../../docs/decisions/2026-12-20-recovery-order.md) stands.

## Reproduce from the experiment directory

```sh
python3 -B -m unittest m60.test_compare
python3 -B recovery/m60-transport/compare.py
python3 -B recovery/m60-transport/compare.py --wait 1
python3 -B recovery/m60-transport/compare.py --interval-ms 7.5 --per-event 4
python3 -B recovery/m60-transport/compare.py --layer 31266 --reuse 0 --layer-decode 0.1
```

M57 checkpoints every packet. All other paths use A. Round bytes up to
16 B packets and each window independently up to whole events. End the
event at the checkpoint. Add --wait idle intervals per checkpoint,
counting at least one for the final empty LL ACK. Multiply total events
by --interval-ms. Multiple packets per event are hypothetical.

Default --packed 57344 B is an **example** including any transmitted
decoder and framing, with --decode 0.1 s. No matched compressed Recovery
measurement exists. The 75,076 B portal in the parent README is a different
image. Assume --switch 1 s, --join 3 s and --rate 100000 useful B/s
including UDP acknowledgements in the rate. Common BLE setup, verification,
losses and retries excluded. AP uses the same illustrative setup budget.

| Interval ms / packets per event / wait | M57 s | A s | Packed direct s | STA reuse s | STA reload s |
|---|---:|---:|---:|---:|---:|
| 10 / 1 / 0 | 56.330 | 56.330 | 35.950 | 32.801 | 33.251 |
| 10 / 1 / 1 | 112.640 | 63.360 | 40.420 | 36.341 | 36.791 |
| 7.5 / 4 / 0 | 42.248 | 10.568 | 6.828 | 9.776 | 10.226 |

Reload sends 176 × 512 B. Reuse assumes a redesigned shared segment
of R verified bytes and sends 90112 − R. Default R rounds raw layer size
down to whole blocks (45056 B for STA, an optimistic 88 blocks saved).
Set --reuse 0 for today's links. Compressed stream bytes give no credit.

## When does switching pay?

Setup (switch + join) must be strictly below direct time minus bootstrap
BLE time, layer decode time and Wi-Fi payload bytes divided by useful rate.
A nonpositive limit rules out a win even with instantaneous setup.
At 10 ms / 1 / 0, full reload costs 0.90112 s of Wi-Fi transfer.
Charge --layer-decode 0.1 s only for compressed layers.

| --layer B | Mode | Total s | Setup limit vs A s | Setup limit vs packed s |
|---|---|---:|---:|---:|
| 45332 | STA raw | 33.251 | 27.079 | 6.699 |
| 52376 | AP raw | 37.651 | 22.679 | 2.299 |
| 31266 | STA compressed | 24.561 | 35.769 | 15.389 |
| 36029 | AP compressed | 27.531 | 32.799 | 12.419 |

Raw STA reuse raises the packed limit to 7.149 s. At 7.5 ms / 4 / 0,
raw STA reload allows only 0.601 s against packed direct. Measure actual
Recovery compression, sustained event capacity and setup before choosing.
