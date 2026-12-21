"""Per-firmware-version Wi-Fi flasher slot table (placements.json). Offline, never authorizes a write.

python3 -B placements.py [catalog.json] [--generated ISO] > ../../hub/report/placements.json

Write maps come only from the reviewed profiles (Top 10 and Sleep 3). Every other
package hash is unsupported until reviewed. Pass a fresh catalog.json to list its new
hashes (also unsupported, flagged for review). The slot is the highest sector-aligned
start in the reviewed free runs, i.e. as far toward the end of the VM as the busy
areas allow.
"""
import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone

from gap_inputs import REPORT, targets
from gaps import scan

S = 4096
SIZES = {"packed": 14 * S, "unpacked": 124 * 1024}
NEEDS_REVIEW = "needs review"
NOTICES = dict(
    occupies="The Wi-Fi flasher keeps a copy of itself in a reserved block of the synth's user memory, chosen for the firmware you have installed.",
    overwrites="Installing it overwrites only space the reviewed firmware map shows as unused.",
    risk="The firmware itself can write over this block later, for example when it saves presets or samples. If that happens the flasher stops working until it is reinstalled.",
    reinstall="Reinstall the flasher from the phone over USB MIDI. This also works when the flasher's self-check fails.",
)
# User-facing name of the data stored right after the slot. Not overwritten, informational.
NEXT_TO = {"amb": "AMB-1 panel settings", "fmini": "FMini-1 user preset banks",
           "mutable": "Mutable Dreams preferences",
           "Tidepool Sleep 3": "Sleep 3 panel presets"}


def sizes_block():
    return {k: dict(bytes=v, sectors=v // S) for k, v in SIZES.items()}


def busy_note(review):
    """Short list of claimed ranges inside the reviewed windows, for the reason text."""
    seen = []
    for a, b, why in review["claims"]:
        if why in ("PRCT", "BTIF", "USR", "KOPOOL2", "KOPOOL3"):
            continue
        if any(a < hi and lo < b for lo, hi in review["windows"]):
            seen.append(f"{why[:48]} [{a:#x},{b:#x})")
    return "; ".join(list(dict.fromkeys(seen))[:4]) + " ..."


def place(row, key):
    out = _place(row, key)
    ok = out["status"] == "ok"
    start = int(out["slot"], 16) if ok else None
    out.update(kib=SIZES[key] // 1024,
               range=f"0x{start:X}-0x{start + SIZES[key] - 1:X}" if ok else None,
               overwrites="nothing (reviewed free space)" if ok else None,
               next_to=NEXT_TO[row["id"]] if ok else None)
    return out


def _place(row, key):
    """Choose the slot for one flasher kind from a reviewed target row."""
    review = scan(row, SIZES)
    review = review.get("provisional") or review
    sectors = SIZES[key] // S
    if review["fits"] is None:
        return dict(status="unsupported", slot=None, sectors=sectors,
                    reason="reviewed profile has no usable window")
    best = None
    for g in review["gaps"]:
        f = g["fits"][key]
        if f["count"] and (best is None or f["last"] > best[0]):
            best = (f["last"], g)
    if best is None:
        largest = review["largest"]
        free = f"largest free run {largest['kib']} KiB" if largest else "no free run"
        return dict(status="unsupported", slot=None, sectors=sectors,
                    reason=f"no {sectors}-sector run in the reviewed VM ({free}); "
                           f"busy: {busy_note(review)}")
    start, g = best
    gap = f"[{g['start']:#x},{g['end']:#x})"
    end = start + SIZES[key]
    return dict(status="ok", slot=f"0x{start:08X}", sectors=sectors,
                reason=f"highest aligned start in free run {gap}, ends at {end:#x}; the VM tail "
                       "is busy (panel 0xDC000, OTA staging 0xE0000, samples), so not the last VM "
                       "part; provisional source review")


def unsupported(reason):
    return {k: dict(status="unsupported", slot=None, sectors=v // S, reason=reason,
                    kib=v // 1024, range=None, overwrites=None, next_to=None)
            for k, v in SIZES.items()}


def reviewed_rows():
    """sha256 -> reviewed target. Top 10 hub rows plus the Sleep 3 profile."""
    rows = {}
    for t in targets():
        if t["rank"] is not None and t["rank"] <= 10 and t["sha256"]:
            rows[t["sha256"]] = t
        elif t["id"] == "Tidepool Sleep 3" and t["sha256"]:
            rows[t["sha256"]] = t
    return rows


def versions(catalog=None):
    cache = json.loads((REPORT / "cache.json").read_text(encoding="utf-8"))
    reviewed = reviewed_rows()
    info = {}  # sha -> dict(names, version)
    with (REPORT / "FM1-Hub-530.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            e = info.setdefault(r["SHA256"], dict(names=[], version=r["版本"]))
            e["names"].append(r["固件"])
    new = {}
    for r in (catalog or {}).get("firmwares", []):
        h = r.get("sha256")
        if h and h not in info:
            e = new.setdefault(h, dict(names=[], version=r.get("version", "")))
            e["names"].append(r.get("name") or r.get("id", "?"))
    out = []
    for h, e in {**info, **new}.items():
        row = reviewed.get(h)
        entry = dict(sha256=h, name=" / ".join(dict.fromkeys(e["names"])),
                     version=e["version"], reviewed=row is not None)
        if row:
            entry.update({k: place(row, k) for k in SIZES})
        else:
            tail = "new hash, not in cache" if h not in cache["by_sha256"] else "no reviewed runtime write map"
            entry.update(unsupported(f"{NEEDS_REVIEW}: {tail}"))
        out.append(entry)
    for h, row in reviewed.items():
        if h not in info and h not in new:  # Sleep 3, local
            entry = dict(sha256=h, name=row["id"], version=row["version"] or "",
                         reviewed=True)
            entry.update({k: place(row, k) for k in SIZES})
            out.append(entry)
    out.sort(key=lambda v: (not v["reviewed"], v["name"], v["sha256"]))
    return out


def build(catalog=None, generated=None):
    cache_bytes = (REPORT / "cache.json").read_bytes()
    cache = json.loads(cache_bytes)
    return dict(schema=1, notices=NOTICES,
                generated=generated or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                catalog=f"{cache['updated']} cache.json sha256:{hashlib.sha256(cache_bytes).hexdigest()[:12]}",
                sizes=sizes_block(), versions=versions(catalog))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("catalog", nargs="?", help="newer catalog.json to flag unknown hashes")
    p.add_argument("--generated")
    a = p.parse_args()
    catalog = json.load(open(a.catalog, encoding="utf-8")) if a.catalog else None
    json.dump(build(catalog, a.generated), sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    main()
