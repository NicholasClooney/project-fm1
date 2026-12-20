# Phase 03 · Full Wi-Fi Loader v1 browser rehearsal

A loopback proof of concept for one synthetic FM-1 package. The phone-sized page starts at the URL a QR scan would open. No QR scan, Wi-Fi radio, resident loader, device access or firmware execution is tested here.

See [PI32v2 sizing](SIZING.md) for the separate build-only probe and its limits.

## Offline checks

Run from `experiments/fm1-ram-portal/` with Rust 2024 and Python 3. The second command also needs locally installed Python Playwright and Chrome. Set `CHROME` to override the default macOS Google Chrome executable. Both commands build in temporary storage, start their own loopback host and generate inputs in memory.

```sh
python3 -B rust-poc/phase3/http_tests.py
python3 -B rust-poc/phase3/browser.py
```

The HTTP suite exercises fragmented reads, short writes, busy rejection, bad framing, timeout, changed and out-of-order sectors, interrupted transfers and whole-array comparison after replay. Headless Chrome at 390 × 844 drops an acknowledgement after a verified write, checks the error and retries all 143 sectors.

For a manual rehearsal, generate only the synthetic fixture and open the printed URL including its dummy fragment. Choose the file, check its range and confirm the simulation. Stop with Ctrl-C.

```sh
mkdir -p scratch
python3 rust-poc/phase3/fixture.py > scratch/mock.fwsc
rustc --edition 2024 -O rust-poc/phase3/host.rs -o scratch/phase3-host
scratch/phase3-host
```

## Boundaries

The browser retains the File. The host converts the fragment into an X-FM1 header via page JavaScript. This demo key offers no security. The shared receiver consumes one POST at a time with a 2048-byte header limit. A complete /check returns a plan ID, first file offset and count. Only sequential 4096-byte slices at /sector/{id}/{index} are accepted. The engine maps them to [0x4000, 0x93000) in a simulated 1 MiB array. Only the last verified response completes the run. CRCs cannot establish authorship or boot compatibility.

Each connection closes after one response. On failure repeat the check and confirm again. Verified sectors can be skipped during replay while the host retains the mock array. The browser, host transport, test oracle and simulated storage are outside the receiver. Restarting this host resets the array. Separate engine tests model torn storage retained across power loss and explicit external reload.

A partial image may never boot. There is no rollback, persistent journal or guaranteed rescue. A real rescue would require independent download mode, a host and a suitable original unit backup with metadata missing from the Wi-Fi image alone. MB 3.0 source cannot establish MB 1.2 behavior. See the [recovery decision](../../docs/decisions/2026-12-20-recovery-order.md).
