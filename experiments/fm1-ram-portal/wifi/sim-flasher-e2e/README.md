# Host end-to-end flasher sim

MB load -> flasher -> upload -> write over a synthetic 1 MiB NOR. No sockets, windows, device, binaries or real firmware. Inputs come from `../phase3/fixture.py`.

```sh
python3 -B wifi/sim-flasher-e2e/run.py            # from experiments/fm1-ram-portal/, ~2 s
E2E_FULL=1 python3 -B wifi/sim-flasher-e2e/run.py # power cut at every erase/program, ~40 s
```

`nor.rs` is a full-array NOR (1->0 programs, 4 KiB erase, torn erase and program on power loss, flipped-bit program). Unlike `phase3/sim.rs` it does not hide the MB or slots, so a stray write fails the comparison. Tests assert MB and slot bytes unchanged, every write inside `[0x4000, 0x93000)`, and the exact final array against the oracle.

Covered: happy path and idempotent re-upload; damaged MB never boots; 15 fixture cases, bit flips, wrong board (identity markers and JEDEC/capacity), truncated, extra byte, 3 MiB oversize all rejected with the array untouched and no stale plan; key, order, changed and short sector misuse; dropped connection and a stalled request dropped by the injected clock; readback mismatch; power loss at each operation (sampled sectors 0, 1, 70, 141, 142 by default) followed by reboot (RAM state gone) and a full re-upload that matches the oracle; lost final acknowledgement.

## Real and stubbed

- Real (part 1): `../m79-flasher/guard.rs` and `receiver.rs` (guard, dry run, key and board checks, routes, replies with `dry`/`erased`/`denied`) over phase3's session and engine. `e2e.rs` supplies only the `mode` module and a shared handle to the NOR so faults can be injected.
- Extra checks for part 1: dry run never writes, guard refuses MB, flasher slot `[0xB9000,0xD9000)`, wrapped addresses and the first sector past the window, wrong board (`chip_ok` false), default key `00000000` refused (403), a competing request gets 409 without resetting the owner's timeout.
- Stub (part 2): `boot_mb` stands in for `boot_sim` (checks a synthetic MB magic and CRC only). Swap it when boot_sim lands.
