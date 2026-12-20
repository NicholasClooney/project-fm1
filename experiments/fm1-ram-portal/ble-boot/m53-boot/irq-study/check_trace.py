"""Offline metadata only. A consistent capture never releases resources."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "radio"))
from bounds import Sample, abort, window
from model import layout, require


def numbers(row, count):
    require(type(row) is list and len(row) == count and
            all(type(n) is int and 0 <= n < 2**32 for n in row), "missing/invalid sample")
    return row


def reset_trace(rows):
    phases = ["pre", "entry", "rti", "mask", "handoff", "init", "attached"]
    require(set(rows) == set(phases), "reset coverage")
    for phase in phases:
        rx, event, guard, enabled, pending, core0, core1 = numbers(rows[phase], 7)
        require(guard <= 1 and enabled <= 3 and pending <= 3, "state")
        require(not (core0 or core1 or pending), "dispatch or pending across reset")
        if phase in ("pre", "attached"):
            require([rx, event, guard, enabled] == [2, 3, 1, 3], "app takeover")
        elif phase == "init":
            require(rx == event == 1 and not enabled, "app default")
        else:
            require(not enabled and rows[phase] == rows["entry"], "boot drift or enable")
    return ["same" if a == b else "changed"
            for a, b in zip(rows["pre"][:2], rows["entry"][:2])]


def polling(events, budget, total):
    # Reference edges come from an independent witness, never the pending bit.
    masks = {29: 256, 45: 1}
    pending = {}
    edges = 0
    last = peak = 0
    for row in events:
        tick, op, irq, seq, bits = numbers(row, 5)
        require(last <= tick and irq in masks, "clock or IRQ")
        last = tick
        mask = masks[irq]
        if op == 0:
            require(not bits and irq not in pending and seq == edges + 1, "coalesced or duplicate")
            edges += 1
            pending[irq] = (seq, tick, 1)
            continue
        require(irq in pending, "spurious service")
        expected, start, step = pending[irq]
        require(seq == expected and op == step, "loss or order")
        if op == 1:
            require(bits & mask, "invisible")
            # ACK consumes the edge even while effective service is outstanding.
            live = sum(masks[src] for src, (_, _, phase) in pending.items() if phase < 3)
            require(not bits & ~live, "unwitnessed pending bit")
        elif op == 2:
            require(bits == mask, "ACK")
        else:
            require(not bits and (irq == 29 or 29 not in pending), "service or RX priority")
            peak = max(peak, tick - start)
            require(0 < tick - start < budget, "latency")
            del pending[irq]
            continue
        pending[irq] = (seq, start, step + 1)
    require(edges == total and not pending and {r[2] for r in events} == {29, 45}, "lost or missing edge")
    return peak


def dma(trace):
    require(set(trace) == {"window", "slots", "runs", "live", "shutdown", "states", "stop_limit"}
            and type(trace["live"]) is list, "DMA coverage")
    base, end, instance = numbers(trace["window"], 3)
    pointers = {k: numbers(v, 2) for k, v in trace["slots"].items()}
    spans = window(base, pointers, instance)
    require(end == spans["tx1"][1], "window end")
    regions = {k: (lo, hi - lo) for k, (lo, hi) in spans.items()}
    for i, region in enumerate(trace["live"]):
        regions[str(i)] = numbers(region, 2)
    layout(regions)
    require(set(trace["runs"]) == set(pointers), "slot coverage")
    last = 0
    for slot in ("rx0", "rx1", "tx0", "tx1"):
        run = trace["runs"][slot]
        require(set(run) == {"times", "bus"}, "run coverage")
        start, done, visible, reuse, match, guards = numbers(run["times"], 6)
        require(last <= start < done <= visible < reuse and match == guards == 1,
                "completion, visibility or guards")
        last = reuse
        cursor = spans[slot][0] + 20
        for beat in run["bus"]:
            tick, address, size, write = numbers(beat, 4)
            require(start <= tick < done, "late or unordered DMA")
            require(write == int(slot.startswith("rx")) and address == cursor and size,
                    "direction or destination")
            start = tick
            cursor += size
        require(cursor == spans[slot][1], "reachability or extent")

    stop, idle, sync, verify, tail = numbers(trace["shutdown"], 5)
    require(last <= stop < idle < sync < verify < tail, "shutdown order")
    samples = []
    for tick, state in zip((idle, verify, tail), trace["states"]):
        busy, primary, secondary, flag, independent, activity = numbers(state, 6)
        require(not (primary or secondary or activity) and independent == 1,
                "shutdown activity or unknown idle")
        samples.append(Sample(tick, bool(busy), flag=bool(flag), dma_idle=True))
    require(len(trace["states"]) == len(samples) == 3, "missing shutdown")
    abort(samples[:2], stop, trace["stop_limit"], 2)
    abort(samples[1:], stop, trace["stop_limit"], 2)
    require(not samples[0].flag, "uncleared flag")
    require(tail - stop < trace["stop_limit"], "tail timeout")


def check(trace):
    require(set(trace) == {"resets", "poll", "total", "budget", "dma"}, "coverage")
    resets = trace["resets"]
    require(set(resets) == {"cold", "software", "watchdog"}, "reset kinds")
    comparisons = {kind: reset_trace(rows) for kind, rows in resets.items()}
    numbers([trace["budget"], trace["total"], trace["dma"]["stop_limit"]], 3)
    peak = polling(trace["poll"], trace["budget"], trace["total"])
    dma(trace["dma"])
    return {"irq29_45": comparisons, "peak_us": peak, "ownership": "UNKNOWN",
            "hardware": "BLOCK", "buffers": "quarantined"}


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate field")
    return result


if __name__ == "__main__":
    try:
        print(json.dumps(check(json.load(sys.stdin, object_pairs_hook=unique)), sort_keys=True))
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError) as error:
        sys.exit(f"BLOCK: {error}")
