"""Offline M61 full-lto lifetime accounting. No image input or device access."""

from dataclasses import dataclass

BASE, TOP = 0x2000, 0x9400
STACKS = (("SSP", TOP, 0x9800), ("SP", 0x9800, 0xA800))
START = 160
RAW = 20288
STREAM = 17417
PACKED = START + 44 + 216 + 4 + STREAM
BSS = 1656
DMA = 1508
SLOT = 16112
OUTPUT = BASE + START
END = BASE + RAW
LIVE = END + BSS
PRIVATE = TOP - BASE
TARGET = 0x9200
TEXT = 340
RESULT = 4
TARGET_PACKED = START + STREAM + TEXT + RESULT
DISJOINT = PACKED + RAW - START + BSS


@dataclass(frozen=True)
class Phase:
    name: str
    spans: tuple

    def free(self):
        cursor = BASE
        used = 0
        for label, lo, hi in sorted(self.spans, key=lambda span: span[1]):
            if not cursor <= lo < hi <= TOP:
                raise ValueError(f"{self.name}: overlap or invalid range for {label}")
            cursor = hi
            used += hi - lo
        return PRIVATE - used


def dma_window(base, live_end=LIVE):
    if base % 4 or not LIVE <= live_end <= base <= TOP - DMA:
        raise ValueError("invalid one-link window")
    # M61 IO offsets from the start of the window, excluding headers.
    for offset, size in ((408, 264), (692, 264), (976, 256), (1252, 256)):
        if offset % 4 or offset + size > DMA:
            raise ValueError("slot escapes DMA window")
    return "DMA", base, base + DMA


def expansion(reserve):
    """Charge a fixed high island throughout, even after the decoder returns."""
    if reserve <= 0 or reserve % 4:
        raise ValueError("invalid decoder reservation")
    limit = TOP - reserve
    source = limit - STREAM
    startup = ("startup", BASE, OUTPUT)
    island = ("decoder", limit, TOP)
    stream = ("stream", source, limit)
    # After the header, u unread bytes produce r remaining bytes. For a
    # valid stream u <= 2*r, including a partially consumed literal.
    # The gap is limit - END - (u-r). Bound it without a particular trace.
    gap = limit - END - (STREAM - 6) // 2
    if gap < 0:
        raise ValueError("unread frontier not proven")
    phases = [
        Phase("decode entry", (startup, stream, island)),
        Phase("CRC/EOF", (startup, ("body", OUTPUT, END), island)),
    ]
    phases.extend(resident(island))
    return phases, gap


def resident(*pinned):
    image = ("raw", BASE, END)
    state = ("BSS", END, LIVE)
    yield Phase("boot/local/rescue", (image, state, *pinned))
    # With a high reservation only test physical separation. The IO gate
    # separately requires a base above the highest live end.
    receive = (image, state, ("DMA", LIVE, LIVE + DMA), *pinned)
    yield Phase("receive", receive)
    yield Phase("stop/drain/quarantine", receive)


def check_io(phase):
    live_end = max(hi for name, _, hi in phase.spans if name != "DMA")
    if dma_window(LIVE, live_end) not in phase.spans:
        raise ValueError("missing DMA window")
    return phase.free()


def report(name, reserve):
    phases, gap = expansion(reserve)
    print(f"{name}: valid-stream gap >= {gap}, "
          f"fixed-stream unread minimum={9145 - (reserve - 264)}")
    for phase in phases:
        ranges = " ".join(f"{name}[{lo:04x},{hi:04x})"
                          for name, lo, hi in phase.spans + STACKS)
        print(f"{phase.name}: {ranges} free={phase.free()}")
    try:
        check_io(phases[-1])
    except ValueError as error:
        print(f"pinned IO BLOCK: {error}")


def placement():
    # External scatter placement only. The linked startup loops after decode.
    return Phase("target entry", (
        ("startup", BASE, OUTPUT),
        ("stream", TARGET - STREAM, TARGET),
        ("code", TARGET, TARGET + TEXT),
        ("result", TARGET + TEXT, TARGET + TEXT + RESULT),
    ))


def main():
    print(f"M61 packed={PACKED} slot={SLOT} excess={PACKED-SLOT}")
    print(f"disjoint={DISJOINT}/{PRIVATE} deficit={DISJOINT-PRIVATE}"
          f" deferred-BSS deficit={DISJOINT-BSS-PRIVATE}")
    report("decode", PACKED - STREAM - START)
    padding = placement().free() - (TARGET - STREAM - OUTPUT)
    print(f"target packed={TARGET_PACKED} excess={TARGET_PACKED-SLOT} "
          f"high padding={padding} nominal SP left={4096-(4+36+12)}")
    report("target", TOP - TARGET)
    for phase in list(resident())[1:]:
        print(f"conditional decoder release: {phase.name} free={check_io(phase)}")
    print("BLOCK: slot, ROM, transfer, stack peaks, DMA drain and RF shutdown unproven")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
