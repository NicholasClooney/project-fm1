# Optional USB diagnostics · offline prototype

M65 explores where a 1 MiB receipt stalls. Only a host build exists. The near-120 s device wait remains unexplained. No package changes or hardware acceptance.

From the experiment root on macOS with Python 3 and Rust 2024, run the checks alone first, then preview their synthetic records.

```sh
python3 -B rust-poc/phase35/usb-debug/check.py
python3 -B rust-poc/phase35/usb-debug/check.py | python3 -B rust-poc/phase35/usb-debug/monitor.py
```

- **check.py** stages a temporary copy of phase35 HTTP with observation points, the receiver, CRC and only the in-memory host TCP adapter. Source drift at a hook fails the build. No socket or device opens.
- **probe.rs** exercises 1048575 and 1048576 bytes with stalled writes, a one-byte short idle upload, slot replacement, error with FIN, timestamp wrap, fairness and a busy sink. The harness checks the screen progress count after every poll and the final display state for each case. Each accepted POST resets its slot. Gate samples at most once per 250 ms globally, rotating slots. Busy drops the sample. No allocation, I/O or retry in hooks or gate. The harness prints selected final snapshots after polling.
- **monitor.py** reads stdin only, drops malformed or oversized lines and prints validated fields. U1 columns are sample ms, slot, accepted body byte count, last successful nonempty feed ms, first Reply ms, Done ms, stop observation and its ms. Times are wrapping u32 poll ticks. A dash means absent. No body, key, CRC, headers or network identifiers.

Reply includes errors. Done means local writes and close requested. Neither proves delivery. Idle is HTTP's existing 10 s abort. Lost and Replaced mean the connection ID vanished or changed, with no distinction between reset, normal closure and radio loss. ErrorAtFin marks completion of an error response after observing FIN on the final buffered slice. A newer upload can overwrite unsampled history. No TCP or timeout changes.

## Why USB stays disconnected

Paths below are under rust-poc/backup. No reusable CDC ACM implementation or simultaneous WiFi and USB validation was found there.

- m-bootloader/rust/src/usb_midi.rs polls USB0, routes input to midi_update::mu_rx, delays 25 ms at startup and can poll about 200 ms for output. Its aligned EP0 and EP1 buffers include receive padding for DMA overrun. Reusing this path would expose update handling and stall polling.
- apps/wifi/bsp/fm1_irq.rs omits vector attachment and radio startup masks interrupts. apps/wifi/main.rs changes system and timer clocks around WiFi. USB selects PLL 48 MHz through CLOCK_CON1. Independent clock stability and polling latency remain unverified.
- apps/wifi/net.rs requires radio DMA below 0x01C20000. The [baseline](../README.md) reports 3328 B DMA, 35584 B low free and 65976 B slot free. A separate link map must verify endpoint reachability, alignment, padding, stack margin and ownership.

Before any device build, review a dedicated transmit-only diagnostic interface with bounded control polling, no update parser, no waits on endpoint readiness and no dependency on host presence. Check clock transitions and WiFi service under host backpressure separately. The offline monitor assumes framed input and supplies no USB transport.
