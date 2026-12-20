"""Trace a known M47 Upkr stream. Never load target code."""
import hashlib
import math
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, "scratch/B/tools")
from pack_stage1 import call_filter, pack


def trace(stream, expected):
    state = pos = offset = 0
    probs = [128] * 641
    out = bytearray()
    costs = []

    def bit(c):
        nonlocal state, pos, cost
        while state < 4096:
            state = state * 256 + stream[pos]
            pos += 1
        high, low = divmod(state, 256)
        p = probs[c]
        if low < p:
            state = high * p + low
            probs[c] += (264 - p) >> 4
            cost -= math.log2(p / 256) / 8
            return 1
        state = (256 - p) * high + low - p
        probs[c] -= (p + 8) >> 4
        cost -= math.log2(1 - p / 256) / 8
        return 0

    def number(c):
        n = 0
        for i in range(32):
            if not bit(c + 2*i):
                return n | 1 << i
            n |= bit(c + 2*i + 1) << i
        raise ValueError("bad number")

    match = False
    while True:
        cost = 0.
        base = (len(out) & 1) << 8
        if bit(base):
            if match or bit(512):
                offset = number(513) - 1
                if not offset:
                    assert out == expected and pos == len(stream)
                    return costs, cost
            n = number(577)
            assert offset <= len(out) and len(out) + n <= len(expected)
            for _ in range(n):
                out.append(out[-offset])
            match = True
        else:
            c = 1
            while c < 256:
                c = 2*c + bit(base+c)
            out.append(c-256)
            match = False
            n = 1
        costs.extend([cost/n] * n)


def rank(path):
    raw = path.with_suffix(".bin").read_bytes()
    packed = path.with_suffix(".pack").read_bytes()
    assert hashlib.sha256(packed).hexdigest() == "8a64788b6c2222277dfe1ee4d067c9e3fa1f27f3170616b15dad8628235459fb"
    costs, eof = trace(packed[8:], call_filter(raw))
    rows = []
    used = set()
    for line in path.with_suffix(".map").read_text().splitlines():
        m = re.fullmatch(r"\s*(\w+)\s+\w+\s+(\w+)\s+1 {17}(.+)", line)
        if not m:
            continue
        at = int(m[1], 16) - 0x1c029d4
        n = int(m[2], 16)
        if m[3] in ("isr_ble_event", "isr_ble_rx"):
            n = 16  # zero-size assembly labels, use their input sections
        if n and 0 <= at < len(raw):
            span = range(at, at+n)
            assert at+n <= len(raw) and used.isdisjoint(span)
            used.update(span)
            rows.append((sum(costs[at:at+n]), m[3], n, at))
    print("mapped", len(used), round(sum(r[0] for r in rows), 2),
          "total", round(sum(costs), 2), "end", round(eof, 2))
    for i, (cost, name, n, at) in enumerate(sorted(rows, reverse=True)[:30], 1):
        print(f"| {i} | `{name}` | {n} | {cost:.1f} |", flush=True)
        if "--zero" in sys.argv and i <= 5:
            masked = raw[:at] + bytes(n) + raw[at+n:]
            print("zero", len(packed)-len(pack(masked, os.environ["UPKR"])), flush=True)


if __name__ == "__main__":
    rank(Path("scratch/m45/gatt-log-small-bare"))
