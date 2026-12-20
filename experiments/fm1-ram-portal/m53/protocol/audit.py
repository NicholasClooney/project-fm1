"""Check the isolated r3 link and derive a synchronous stack bound."""
import re
from pathlib import Path

d = Path("scratch/m53/protocol")
layout = (d / "link.map").read_text()
asm = (d / "asm").read_text()
assert "elf32-pi32v2" in asm and "<unknown>" not in asm
objects = set(re.findall(r"(\S+\.o):\(", layout))
assert objects == {str(d / (s + ".o")) for s in ("link", "runtime", "probe")}
sections = {key: int(size, 16) for size, key in re.findall(
    r"^\s*\w+\s+\w+\s+(\w+)\s+\d+ (\.\w+)$", layout, re.M)}
assert sections[".text"] == 2498 and sections[".rodata"] == 117
assert sections.get(".data", 0) == 0 and sections[".bss"] == 112
assert (d / "raw").stat().st_size == 2615

frames = {}
for src in ("probe", "link", "runtime"):
    for row in (d / (src + ".su")).read_text().splitlines():
        name, size, kind = row.split()
        assert kind == "static"
        frames[name.split(":")[-1]] = int(size)
edges = {}
for line in asm.splitlines():
    label = re.search(r"<(\w+)>:$", line)
    if label:
        current = label[1]
        edges[current] = set()
    if re.search(r"\b(call|goto)\b", line):
        dest = re.search(r"<(\w+)(?:\+[^>]+)?>", line)
        assert dest, line
        if dest[1] != current or "call" in line:
            edges[current].add(dest[1])

seen = set()


def bound(name, path=()):
    assert name not in path
    seen.add(name)
    # Count tail branches as calls too. The step switch stays within step.
    return frames[name] + max((bound(n, path + (name,)) for n in edges[name]), default=0)


peak = bound("step")
assert seen == frames.keys() == edges.keys()
assert set("advertise scan connect_link tick receive tx_done disconnect_link".split()) <= seen
assert peak == 188
print("raw 2615, BSS 112, synchronous stack bound", peak)
