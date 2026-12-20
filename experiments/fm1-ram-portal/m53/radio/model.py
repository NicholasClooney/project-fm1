"""Offline trace assertions only. No path here can authorize a radio."""

from dataclasses import dataclass


class Block(ValueError):
    """Discard this session. Outstanding resources remain quarantined."""


def require(condition, reason):
    if not condition:
        raise Block(reason)


def layout(regions):
    """Exclusive RAM offsets, including every live boot allocation."""
    ends = {}
    for name, (start, size) in regions.items():
        end = start + size
        require(0x2000 <= start < end <= 0x9400, f"{name}: reserved or invalid")
        for other, (lo, hi) in ends.items():
            require(end <= lo or hi <= start, f"{name} overlaps {other}")
        ends[name] = start, end
    return ends


def vector_write(first, count=1):
    require(0 <= first < first + count <= 128, "invalid vector span")
    layout({"vector": (0x7FE00 + 4 * first, 4 * count)})


# Ordered obligations, not a register program. Capture groups from
# docs/research/rf-minimization.md. One synthetic tick represents one us.
START = (
    "watchdog", "claim_timer", "pll_start", "pll_lock",
    "g2", "g3", "g4", "mask_burst", "g5_16_writes", "unmask_burst",
    "g6_live_read", "vco_start", "vco_done", "bank_write",
    "trim_start", "trim_done", "g8_write", "g8_next", "g10_readback",
    "lut_bank", "lut_rx_dc", "attenuation_reset", "bt_compensation", "ready",
)
WAIT = {"g2": 28, "g3": 62, "g8_write": 37, "g8_next": 30}
STOP = ("stop_input", "stop_schedule", "mask", "drained", "rf_off",
        "clear_pending", "restore", "release_timer", "watchdog_off", "sync")
# Arbitrary host deadlines, independent of the captured minimum delays.
LIMIT = 100
WATCHDOG = 500


@dataclass(frozen=True)
class Event:
    tick: int
    op: str
    slot: str = ""
    length: int = 0


def check(regions, events):
    """Validate one finite, abstract session. No vector or MMIO operations."""
    spans = layout(regions)
    dma = {}  # slot -> start tick
    pending = {}  # completion awaits service, buffer still owned
    handler = None
    phase = stop = 0
    last = fed = 0
    for event in events:
        now, op, slot = event.tick, event.op, event.slot
        require(op != "reset", "reset: session invalid, ownership unknown")
        require(stop < len(STOP), "after shutdown")
        require(0 <= now - last <= LIMIT, "clock or step timeout")
        require(now - fed <= WATCHDOG, "watchdog expired")
        if stop:
            require(now - shutdown <= WATCHDOG, "shutdown timeout")
        require(all(now - t <= LIMIT for t in dma.values()), "stuck DMA")
        require(all(now - t <= LIMIT for t in pending.values()), "IRQ timeout")
        if phase < len(START):
            require(op == START[phase], f"expected {START[phase]}")
            if phase:
                require(now - last >= WAIT.get(START[phase - 1], 0), "short wait")
            if not phase:
                fed = now
            phase += 1
        elif op in STOP:
            require(op == STOP[stop], f"expected {STOP[stop]}")
            require(handler is None, "active handler")
            if op == "stop_input":
                shutdown = now
            if op == "mask":
                require(not pending, "unserviced IRQ")
            if op == "drained":
                require(not dma and not pending, "busy at drain")
            stop += 1
        elif op == "feed":
            require(stop <= STOP.index("watchdog_off"), "watchdog off")
            fed = now
        elif op == "submit":
            require(slot in ("rx0", "rx1", "tx0", "tx1") and slot in spans,
                    "unknown DMA slot")
            lo, hi = spans[slot]
            require(lo % 4 == 0 and 0 < event.length <= hi - lo, "DMA extent")
            require(slot not in dma and slot not in pending, "early reuse")
            require(not stop and handler is None, "submission closed")
            dma[slot] = now
        elif op == "complete":
            require(slot in dma, "unexpected completion")
            del dma[slot]
            pending[slot] = now
        elif op in ("rx_irq", "event_irq", "masked_drain"):
            require(handler is None and slot in pending, "nested or spurious")
            if stop > STOP.index("mask"):
                require(op == "masked_drain", "IRQ masked")
                del pending[slot]
            else:
                require(op == ("rx_irq" if slot.startswith("rx") else "event_irq"),
                        "wrong source")
                handler = slot
        elif op == "return":
            require(handler is not None and handler == slot, "wrong handler")
            del pending[slot]
            handler = None
        else:
            raise Block(f"unsupported operation: {op}")
        last = now
    require(stop == len(STOP), "incomplete shutdown")
    return "MODEL ONLY"
