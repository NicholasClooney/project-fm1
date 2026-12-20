#!/usr/bin/env python3
"""M44 greedy Upkr stream for pack_stage1.py. Accept but ignore level flags."""
from pathlib import Path
import sys


def encode(data):
    p, events, last = [128]*641, [], {}

    def bit(c, b):
        q = p[c]
        events.append((q, 0) if b else (256-q, q))
        p[c] += (264-q)//16 if b else -((q+8)//16)

    def num(c, n):
        while n > 1:
            bit(c, 1)
            bit(c+1, n&1)
            c, n = c+2, n>>1
        bit(c, 0)

    i = prev = 0
    while True:
        base = (i&1)*256
        end = i == len(data)
        j = last.get(data[i:i+3])
        match = end or j is not None
        bit(base, match)
        n = 1
        if match:
            if not prev:
                bit(512, 1)
            if end:
                num(513, 1)
                break
            while i+n < len(data) and data[j+n] == data[i+n]:
                n += 1
            num(513, i-j+1)
            num(577, n)
        else:
            c = 1
            for k in reversed(range(8)):
                b = data[i]>>k & 1
                bit(base+c, b)
                c = 2*c+b
        for k in range(i, i+n):
            last[data[k:k+3]] = k
        prev, i = match, i+n

    # rANS emits the recorded bits in reverse order.
    x, out = 4096, []
    for freq, start in reversed(events):
        if x >= 4096*freq:
            out.append(x&255)
            x >>= 8
        x = (x//freq)*256 + x%freq + start
    while x:
        out.append(x&255)
        x >>= 8
    return bytes(reversed(out))


if __name__ == "__main__":
    Path(sys.argv[-1]).write_bytes(encode(Path(sys.argv[-2]).read_bytes()))
