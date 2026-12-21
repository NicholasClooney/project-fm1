"""Offline checks for the M80 variants (no toolchain): every variant applies to the staged tree, the
page gzip round-trips, and the default tree is untouched by an empty variant list.
    python3 -B wifi/m80-size/check.py            (from the experiment root)"""
import gzip
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path("wifi/m80-size").resolve()))
import build_variant  # noqa: E402
import variants  # noqa: E402

m79, size = build_variant.m79, build_variant.size


def tree(write, names):
    tmp = tempfile.mkdtemp(dir="scratch")
    root = Path(tmp) / "t"
    size.stage(root)
    m79.overlay(root, write)
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    variants.apply(root, names, write)
    return root, before


def main():
    Path("scratch").mkdir(exist_ok=True)
    root, before = tree(True, [])
    assert all(p.read_bytes() == b for p, b in before.items()), "empty variant list changed the tree"
    for name in sorted(variants.VARIANTS):
        for write in (False, True):
            root, before = tree(write, [name])
            changed = [p for p, b in before.items() if p.read_bytes() != b]
            if not changed and name not in ("opt-s", "opt-2"):
                raise SystemExit(f"{name}: changed nothing")
    root, before = tree(True, ["page-gz"])
    page = root / "apps/wifi/index.html"
    assert gzip.decompress(page.read_bytes()) == next(b for p, b in before.items() if p == page)
    assert b"Content-Encoding: gzip" in (root / "apps/wifi/http.rs").read_bytes()
    everything = [n for n in variants.VARIANTS if n not in ("opt-2", "opt-s", "link-oz", "link-o1", "link-o2", "inline-150")
                  and not n.startswith("size-attrs-")]
    tree(True, everything + ["link-o2", "size-attrs"])
    print("variants apply:", len(variants.VARIANTS), "ok; page gzip round trip ok; full stack applies")


if __name__ == "__main__":
    main()
