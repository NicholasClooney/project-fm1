"""Lossless transfer scenarios. All rates and timings are assumptions."""
import argparse
import math
from typing import NamedTuple

IMAGE = 90112
PAYLOAD = 16


def ceildiv(n, d):
    return (n + d - 1) // d


class Transfer(NamedTuple):
    packets: int
    checkpoints: int
    events: int


def ble(size, per_event, wait, window=8):
    """End a data event at each checkpoint. Count final LL ACK once."""
    if min(size, per_event, window) <= 0 or wait < 0:
        raise ValueError("invalid BLE scenario")
    packets = ceildiv(size, PAYLOAD)
    full, tail = divmod(packets, window)
    checks = full + bool(tail)
    data = full * ceildiv(window, per_event) + ceildiv(tail, per_event)
    return Transfer(packets, checks, data + wait * (checks - 1) + max(1, wait))


def compare(layer, reuse, packed, interval_ms, per_event, wait, switch, join, rate, decode, layer_decode=0):
    if not (layer > 0 and 0 <= reuse <= min(layer, IMAGE) and packed > 0):
        raise ValueError("invalid layer, reusable or compressed byte count")
    if not all(math.isfinite(v) and v >= 0 for v in (interval_ms, switch, join, rate, decode, layer_decode)):
        raise ValueError("expected finite nonnegative costs")
    if not interval_ms or not rate:
        raise ValueError("interval and rate must be positive")
    rows = {}
    for name, size, window, credit in (
        ("M57", IMAGE, 1, None),
        ("A", IMAGE, 8, None),
        ("packed", packed, 8, None),
        ("reuse", layer, 8, reuse),
        ("reload", layer, 8, 0),
    ):
        tx = ble(size, per_event, wait, window)
        wireless = 0 if credit is None else IMAGE - credit
        base = tx.events * interval_ms / 1000 + wireless / rate
        if name == "packed":
            base += decode
        limits = None
        if credit is not None:
            base += layer_decode
            limits = tuple(rows[key][2] - base for key in ("A", "packed"))
            base += switch + join
        rows[name] = tx, wireless, base, limits
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name, default in dict(layer=45332, reuse=None, packed=57344, interval_ms=10.0,
                              per_event=1, wait=0, switch=1.0, join=3.0,
                              rate=100000.0, decode=0.1, layer_decode=0.0).items():
        parser.add_argument("--" + name.replace("_", "-"), default=default,
                            type=float if isinstance(default, float) else int)
    args = parser.parse_args()
    if args.reuse is None:
        args.reuse = min(args.layer, IMAGE) // 512 * 512
    try:
        rows = compare(**vars(args))
    except ValueError as error:
        parser.error(str(error))
    print("MODEL", vars(args))
    print("path packets checkpoints events wifi_B total_s max_setup_vs_A_s max_setup_vs_packed_s")
    for name, (tx, wireless, seconds, limits) in rows.items():
        print(name, *tx, wireless, f"{seconds:.5f}", *(f"{x:.5f}" for x in limits or ()))


if __name__ == "__main__":
    main()
