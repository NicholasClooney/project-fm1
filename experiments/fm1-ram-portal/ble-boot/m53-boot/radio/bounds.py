"""WL82 arithmetic and refusal tests. No MMIO, vector writes or release path."""

from dataclasses import dataclass

from model import Block, layout, require


def window(base, pointers, instance=0x8040):
    """Check the one-link layout from BLE-HW-FACTS §4 against M53 A."""
    require(type(base) is int and base % 4 == 0, "unaligned window")
    require(instance == 0x8040, "wrong control block")
    require(set(pointers) == {"rx0", "rx1", "tx0", "tx1"}, "missing slot")
    regions = {"boot": (0x2000, 4192), "table": (base, 64),
               "control": (base + 64, 324)}
    cursor = base + 388
    for slot in ("rx0", "rx1", "tx0", "tx1"):
        offset, capacity = pointers[slot]
        require(type(offset) is int and 0 <= offset < 65536, "offset")
        require(capacity == (264 if slot.startswith("rx") else 256), "capacity")
        require(base + offset == cursor + 20, "payload pointer")
        regions[slot] = (cursor, capacity + 20)
        cursor += capacity + 20
    return layout(regions)


def slack(connect, *, visibility, gap, contention, service, commit, guard):
    """Synthetic worst-case components in us, from packet end to engine effect."""
    costs = (visibility, gap, contention, service, commit, guard)
    require(all(type(n) is int and n >= 0 for n in costs), "unknown cost")
    require(type(connect) is bool and guard > 0 and service > 0, "invalid budget")
    remaining = (1250 if connect else 7500) - sum(costs)
    require(remaining > 0, "deadline")
    return remaining


@dataclass(frozen=True)
class Sample:
    tick: int
    busy: bool
    primary: int = 0
    secondary: int = 0
    flag: bool = False
    dma_idle: bool = False
    reset: bool = False


def abort(samples, start, span, limit):
    """After stop/mask, observe idle, then recheck after abstract clear and sync.

    Every exit invalidates the transfer. Even two clean observations cannot
    prove physical quiescence. The DMA oracle is deliberately independent.
    """
    require(0 < span < 2**31 and 0 < limit <= 65536, "invalid limits")
    require(0 <= start < 2**32, "invalid start")
    elapsed = 0
    verify = False
    stream = iter(samples)
    for _ in range(limit):
        s = next(stream, None)
        require(s is not None and not s.reset, "interrupted")
        delta = (s.tick - start) % 2**32
        require(0 <= s.tick < 2**32 and elapsed <= delta < span, "clock or timeout")
        elapsed = delta
        idle = not s.busy and s.dma_idle
        if verify:
            require(idle and not (s.primary or s.secondary or s.flag), "late activity")
            return "MODEL ONLY: discarded"
        verify = idle
    raise Block("poll cap")


def vco_trace(steps):
    """Validate synthetic bisection evidence, never select or program a band."""
    low, high = 0, 63
    found = False
    for band, status, edge1, edge2, settle in steps:
        require(not found and low <= high, "extra measurement")
        require(band == (low + high) // 2, "unexpected band")
        require(edge1 >= 2 and edge2 >= 2 and settle >= 50, "short VCO wait")
        require(status in ("low", "high", "in_range"), "invalid measurement")
        if status == "low":
            low = band + 1
        elif status == "high":
            high = band - 1
        else:
            found = True
    require(found, "no valid band")
