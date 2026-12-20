# M70 real-device RAM test script

A short hand script for the first hardware run of the M70 Phase 3.5 probe (exact response length, receipt before FIN). RAM only: USB `run-ram` to `0x01C30000`. No flashing, no ROM writes, no recovery steps. Stop on any anomaly.

## Prepare (host)

1. Back up the FM-1 data first. Keep the FM-1 off until step 4.
2. Build the image (needs the PI32v2 LLVM and Rust kits, see [phase35 README](../../wifi/phase35/README.md#run-offline-from-the-experiment-root)). From the experiment root:
   `python3 -B wifi/phase35/build.py --keep` (with `TOOLCHAIN` and `PI32V2_RUST` set) writes `scratch/m70/recovery.app` in your own checkout, not in a worker worktree (gitignored, never commit).
3. Copy it to `wifi/phase2/recovery.app`, beside the one launcher `wifi/phase2/launch.py`. Do not overwrite an existing one by accident (gitignored). Copy `wifi/portal/wifi.example.txt` to `wifi.txt` in the experiment root with an isolated WPA2 test network and a throwaway password.
4. `python3 wifi/phase2/launch.py wifi.txt` must print `APP1 and config valid. Dry run only.`
   The launcher writes a fresh random session key into the image and refuses an all-zero one. It finds M-Flasher in `/Applications/M-Flasher.app`, else `m-flasher` on PATH. The device itself shows “No session key” instead of a QR if the key is still zero.
5. Record the SHA-256 of `recovery.app` in the table below.

Network: a separate WPA2 SSID with no internet, client isolation off, only the phone and the FM-1 on it.

## Run

1. FM-1 into DOWNLOAD MODE, then `python3 wifi/phase2/launch.py wifi.txt --run`. The screen shows the QR and IP.
2. Phone on the same network. Scan the QR (the fragment holds the key; rescan after any 403).
3. Upload the presets in this order, one at a time, with an explicit send each time. Same generated source (bytes 0 to 255 repeating). Run the last two back to back:

| Order | Preset | Bytes | Expected CRC32 |
| ---: | --- | ---: | --- |
| 1 | 4 KiB | 4096 | `a2912082` |
| 2 | 200 KiB | 204800 | `fa8191cc` |
| 3 | 256 KiB | 262144 | `c790bff6` |
| 4 | 1 MiB − 1 B | 1048575 | `04a8505f` |
| 5 | 1 MiB | 1048576 | `04d0e435` |

4. For each run record the CRC32 shown by the device and the browser receipt, the time the browser bar reaches full, and the time the final state appears (“设备回执校验成功”, or the device `Reply queued` plus whatever the browser shows). Use a phone stopwatch or the browser elapsed time.
5. REC exits. Power the FM-1 off after the last run.

## Stop on any anomaly

Stop the whole test, power off, write down the screen text and browser message, and report. Anomalies: CRC or byte count mismatch, `Early FIN`, `TCP lost`, `Excess data`, `RX timeout`, `Reply lost`, `TX timeout`, browser wait over 120 s, a 403 or 409 that a single rescan does not clear, frozen or blank screen, Wi-Fi loss. Do not retry, do not recover, do not flash. A failure leaves the transfer unconfirmed.

## Results

| Field | Value |
| --- | --- |
| Date / operator | |
| recovery.app SHA-256 | |
| Source commit | |
| Network | |

| # | Bytes | Expected CRC32 | Device CRC32 | Browser receipt (bytes, CRC32) | Bar full (s) | Final state (s) | Device final text | Browser final text | Anomaly |
| ---: | ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 1 | 4096 | `a2912082` | | | | | | | |
| 2 | 204800 | `fa8191cc` | | | | | | | |
| 3 | 262144 | `c790bff6` | | | | | | | |
| 4 | 1048575 | `04a8505f` | | | | | | | |
| 5 | 1048576 | `04d0e435` | | | | | | | |

Compare the gap between bar-full and final state across rows. A long gap only on 1 MiB, as in the M64 report, points at reply framing and not at the upload.

## Recorded result (2026-12-20, user run)

Image sha256 `0a27d44dafa0f6d1b8ffa2617874c8489f73bd92a014ae6926914027c0daffe2`, launched with `wifi/phase2/launch.py` over USB `run-ram`. RAM only, nothing flashed.

| Client | Sizes | Result |
| --- | --- | --- |
| Mac browser | 4 KiB, 200 KiB, 256 KiB, 1 MiB − 1 B, 1 MiB | All five passed. |
| iPhone | 4 KiB and 200 KiB passed; 256 KiB, 512 KiB, 768 KiB and 1 MiB failed | Size-dependent and phone-specific: the Mac passed all five. Later the iPhone could not reach the network at all while a roommate's phone could. Cause unknown, hypotheses pending. |

No per-row timings (bar full, final state) were recorded, so the table above stays empty and the M64 1 MiB gap question is not answered. The iPhone failure at 256 KiB and above is unexplained. [Hypotheses](../product/ideas.md) were read from code only (the 500 ms blocking redraw, the 10 s idle reset, the 8 KiB receive window, a second connection) and nothing was measured. The code has no 256 KiB limit, so the split looks time or loss related. Record the exact browser message, the FM-1 final line and its byte count for the next run.

Two bugs came up before the passing run, both fixed:

- The root `launch.py` left the placeholder session key `00000000`, so the QR carried it and every `/probe` got 403. Fix: one launcher, `wifi/phase2/launch.py`, writes a random key and refuses an all-zero one. The device shows “No session key” instead of a QR if it is still zero.
- The root launcher also failed with FileNotFoundError on macOS without `m-flasher` on PATH. The surviving launcher finds `/Applications/M-Flasher.app` first.
- The launcher now prints the session key (`Session key: XXXXXXXX`) so the page can be opened by hand.

## Read the final screen (counter build)

Counters count from the moment the upload's request headers were accepted (a new transfer starts them again), so they describe one transfer, not the whole session. The bar's first word is `WiFi lost` only when the access point dropped the device, and `Radio off` after a normal REC.

The session ends on REC or when the access point drops the device. The screen then keeps the bar (bytes received and state, for example `Aborted`, `RX timeout`, `Reply queued`) and shows the TCP counters over the old QR area. After REC the radio is already off, and the screen waits for a **second REC press** before the app returns. The same counters go to one `log!` line in RAM (read with `tools/run.py --reader` after a clean exit).

| Row | Meaning |
| --- | --- |
| `result` | First row. `result OK` only when every declared byte was received, the receipt was queued, all reply bytes are acked and the FIN is acked. Otherwise `result FAIL <cause>`: `no upload`, `aborted`, `wifi lost`, `rx timeout`, `short rx`, `tcp lost`, `excess data`, `rx error`, `reply not queued`, `reply lost`, `reply tx timeout`, `no reply data`, `reply unacked` or `fin unacked`. The device cannot compare the CRC with the file, so the browser's receipt check still decides. `Reply queued` in the bar is normal even on success. |
| `in` / `out` | TCP segments received and sent. |
| `rtx` | Segments the device sent again after a timeout or fast retransmit. |
| `tmo` | Retransmit timeouts. |
| `fast` | Fast retransmits (three duplicate ACKs). |
| `ooo` | Segments dropped because they arrived out of order and could not be kept. |
| `held` | Out-of-order segments kept until the gap filled. |
| `sum` | Segments dropped for a bad TCP checksum. |
| `rst` | Resets the device sent. |
| `evict` | Connections evicted to make room. |
| `stall` | The longest time the screen redraw blocked the loop, in ms. |
| `reply acked` / `reply left` | Reply bytes the phone acknowledged, and reply bytes not yet acknowledged. |
| `fin sent` / `acked` | 1 once the device sent its FIN, 1 once the phone acknowledged it. |
| `end` | `REC` when the user ended it, `WiFi lost` when the access point sent the device away. |

Read it together with the browser's message and the byte count in the bar.

## iPhone retest (receipt in the response headers)

The reply now repeats the receipt in two response headers, `X-FM1-Bytes` and `X-FM1-CRC32`. The page confirms the transfer from the headers as soon as they arrive, so a phone that never finishes the body (seen at 256 KiB: bar full, stuck on "已收到响应头，等待完整回执正文…" while the device said `result OK`) still shows success. A body that later disagrees shows "响应头已确认，但回执正文与之不一致，请勿采信". Headers that disagree with the data show "校验失败，回执不匹配".

Run each size in its own launch, so one failure cannot taint the next. Power-cycle into DOWNLOAD MODE and `launch.py wifi.txt --run` each time, then scan the new QR. Order: 200 KiB (a size that already worked), then 256 KiB (the failing one), then 1 MiB.

For each launch, send once, wait until the phone text stops changing or 2 minutes pass, then press REC and read the final screen (a second REC leaves). Photograph:

1. The phone page: the whole status text, the bar and the elapsed seconds line.
2. The FM-1 final screen: the `result` row, every counter row and the bar (bytes, state, CRC).

Record per launch: size, the phone's exact status text, whether it appeared by itself or only after the body, the `result` row, `stall`, `rtx`/`tmo`/`fast`/`ooo`, and the device CRC against the expected one in the table above. If 256 KiB still shows the old waiting text, note whether the device says `result OK` (then the phone's body handling is the problem) or `result FAIL` (read the cause). Stop after the first anomaly.

### Result (2026-12-21, user run, image sha256 `3a9ad7bb…9fe145c`)

On the iPhone with the header-receipt build, all sends succeeded, including the sizes that failed before (256 KiB and above). The fix works for the user's goal: the page confirms the transfer from the headers. No photos or counters were provided, so the `result` row, counters and timings of this run are not recorded.

The root cause of the body stall is still unexplained. The headers path bypasses it; it does not show why iOS received the headers but never finished the body, even though the device had the 150 B reply and FIN acknowledged. The code shows no device-side difference between the 200 KiB and 256 KiB replies. Do not treat the stall as fixed in the transport. If it matters later, repeat a run with photos and counters and check whether the old waiting text still appears before the headers confirm.

**Separate phone-side network drop (same run).** At the very start of the retest one upload stopped halfway with Safari "cannot connect to server". Turning the iPhone Wi-Fi off and on fixed it, and every send after that succeeded. This is a phone-side network drop, the same family as the earlier "the iPhone cannot reach the network while a roommate's phone can". It is not the body stall above. Hypothesis only, unmeasured: iOS on a network with no internet falls back to cellular (Wi-Fi Assist) or the Wi-Fi link sleeps.

For the next run: turn off cellular data or Wi-Fi Assist on the phone first. If a drop happens, photograph the FM-1 screen before touching the phone (the `result` row, and whether the end line says `WiFi lost`), then toggle Wi-Fi.
