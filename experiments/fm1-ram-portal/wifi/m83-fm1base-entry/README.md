# M83 · fm1-base wireless-update entry (sizing only)

Measures what it costs to add a "wireless update" entry to firmware built on fm1-base: receive our Wi-Fi RAM flasher into RAM, check it, hand off. **Measure, do not ship.** Nothing here was flashed or run on a device. Findings: [fm1-base-wifi-entry.md](../../docs/research/fm1-base-wifi-entry.md).

## Files

| File | What |
|---|---|
| `entry/m83_entry.[ch]` | Receiver core: SHA-256, pinned length and hash, per-datagram state machine. A pure function over one datagram, no radio. 1,260 B at `-Os` for PI32v2. |
| `entry/m83_entry_dev.c` | fm1-base glue (`plat_net_udp_*`, `plat_wifi_on`) and the handoff sketch (`cli`, jump to `0x01C30000`). Not a working handoff: see the research note. |
| `entry/host_test.c`, `entry/run_host_test.sh` | Native test: SHA-256 known answers, wrong code, wrong length, 30% loss, duplicates, reordering, corrupted byte, window timeout. |
| `build_measure.py` | Builds nine fm1-base variants in `scratch/` (Sleep 3 and the `ble_own` template, each plain, with the own Wi-Fi stack, with the entry; Sleep 3 also with `wifi_ap` and with `plat_restart`) and writes `results.json`. |

## Wire format (prototype, UDP port 4083, little-endian)

- `F W 01 00 code16 len32`: BEGIN. `code` is the 4-digit code the panel shows after the user chooses the entry; `len` must equal the pinned flasher length.
- `F W 02 00 seq16 bytes`: DATA, 448 B each, in order only. The last chunk is short.
- `F W 03 why next16 state 00`: ACK from the device (`why` 0 ok, 1 code, 2 length, 3 order, 4 hash). `next` is the next sequence it wants; a sender resends from there.
- The device stays silent when not armed (the window is 120 s from the panel action).

## Run

```sh
entry/run_host_test.sh                       # host test, output in scratch/m83/host
# device-size build (macOS, open toolchain; no JieLi SDK, no container):
cd base && uv sync --frozen && cd ..          # in a copy of the Sleep 3 tree (it must equal fm1-base 3a13209)
python3 -B wifi/m83-fm1base-entry/build_measure.py --tp PATH/TO/tp --toolchain PATH/TO/pi32v2-llvm/bin
```

`build_measure.py` ends each build at the package step on purpose: the three JieLi SDK files are replaced by empty stand-ins, so no package or `.fwsc` exists. Output stays in `scratch/` (gitignored). Open-toolchain workaround on the scratch copy only: `tp_engine.c` gets a `memcpy` declaration, since that toolchain has no `string.h`.
