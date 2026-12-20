"""Offline per-target Loader placement screen. Never authorizes installation."""
import argparse
import json

from flashmap import S, overlap

LIMIT = 1 << 20
BOOT = 0x4000
WARNINGS = [
    "Boot discovery after relocation, target execution and pointer survival unverified.",
    "VM wipe, migration, rollback, interrupted handoff and erase/write coverage unverified.",
    "Partial source pins and release equivalence require independent verification.",
    "Budgets include overhead. Actual sizes unmeasured. No compatibility or Wi-Fi recommendation.",
]


def up(n):
    return (n + S - 1) // S * S


def down(n):
    return n // S * S


def span(a, b):
    if type(a) != int or type(b) != int or not 0 <= a < b <= LIMIT:
        raise ValueError(f"invalid physical span [{a}, {b})")
    return a, b


def union(intervals):
    merged = []
    for a, b in sorted(intervals):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def subtract(windows, blocks):
    for cursor, end in windows:
        for a, b in blocks:
            if overlap(cursor, end, a, b):
                if cursor < a:
                    yield cursor, a
                cursor = b
                if cursor >= end:
                    break
        if cursor < end:
            yield cursor, end


def sectors(a, b):
    span(a, b)
    return down(a), up(b)


def claims(row):
    end = row["install_end"]
    if end is not None:
        span(BOOT, end)
    for a, b, reason in row["claims"] or []:
        yield (*sectors(a, b), reason)
    if end is not None:
        yield BOOT, up(end), "write: application slot"


def transition(row, old, loader):
    risks = []
    if old:
        known = list(claims(old))
        for source, prefix in ((old, ""), (old.get("provisional"), "provisional_")):
            if source:
                for a, b, reason in claims(source):
                    if prefix and (a, b, reason) in known:
                        continue
                    kind = "old_erase" if reason.startswith("erase:") else "old_data"
                    risks.append((a, b, prefix + kind, reason))
    new_end = row["install_end"]
    old_end = old and old["install_end"]
    tail = None
    if old_end is not None and new_end is not None:
        tail = []
        if new_end < old_end:
            tail = [new_end, old_end]
            risks.append((*sectors(*tail), "tail_cleanup", "possible slot shrink erase"))
    loss = []
    if loader:
        risks.append((*loader, "new_copy", "possible loss of previous loader"))
        incoming = list(claims(row))
        if tail:
            incoming.append((*sectors(*tail), "erase: possible slot shrink"))
        for a, b, reason in incoming:
            if reason.startswith(("write:", "erase:")) and overlap(a, b, *loader):
                loss.append([max(a, loader[0]), min(b, loader[1]), reason])
    return dict(previous_id=old and old["id"], previous_loader=loader,
                previous_unknowns=old and old["unknowns"],
                tail_cleanup=tail, hazards=risks, previous_loader_hits=loss if loader else None)


def starts(a, b):
    return dict(first=a, last=b, count=(b - a) // S + 1) if a <= b else dict(
        first=None, last=None, count=0)


def gap(a, b, sizes, hazards):
    fits = {key: starts(a, b - size) for key, size in sizes.items()}
    hits = []
    for low, high, kind, reason in hazards:
        if overlap(low, high, a, b):
            left, right = max(a, low), min(b, high)
            # A copy intersects [left,right) iff left-size < start < right.
            affected = {key: starts(max(a, left - size + S), min(b - size, right - S))
                        for key, size in sizes.items()}
            hits.append(dict(kind=kind, reason=reason, start=left, end=right,
                             kib=(right-left)//1024, affected=affected))
    return dict(start=a, end=b, kib=(b-a)//1024, fits=fits, warnings=hits)


def scan(row, sizes, old=None, loader=None):
    exclusions = [(0, BOOT, "boot"), (0xE9000, 0xFC000, "protected BTIF/USR"),
                  *claims(row)]
    change = transition(row, old, loader)
    windows = []
    for a, b in row["windows"] or []:
        span(a, b)
        if up(a) < down(b):
            windows.append((up(a), down(b)))
    windows = union(windows)
    result = dict(row, transition=change, exclusions=exclusions,
                  unscreened=list(subtract([(0, LIMIT)], windows)),
                  boot="UNVERIFIED", install_authorized=False,
                  status="UNKNOWN", gaps=None, largest=None, fits=None)
    if row.get("provisional") is not None:
        result["provisional"] = scan(row["provisional"], sizes, old, loader)
    if not windows or not row["claims"]:
        result["unscreened"] = [(0, LIMIT)]
        return result
    blocks = union((a, b) for a, b, _ in exclusions)
    gaps = [gap(a, b, sizes, change["hazards"]) for a, b in subtract(windows, blocks)]
    counts = {key: sum(g["fits"][key]["count"] for g in gaps) for key in sizes}
    result.update(status="SCREENED_WINDOWS", gaps=gaps, fits=counts,
                  largest=max(gaps, key=lambda g: g["kib"], default=None))
    return result


def coverage(rows, sizes):
    summary = {}
    for mode in ("strict", "provisional"):
        summary[mode] = {}
        for key in sizes:
            buckets = {name: dict(rows=0, known_installs=0, missing_installs=0)
                       for name in ("candidate", "zero_in_windows", "unknown")}
            for row in rows:
                source = row if mode == "strict" else row.get(mode)
                counts = source and source["fits"]
                label = "unknown" if counts is None else (
                    "candidate" if counts[key] else "zero_in_windows")
                bucket = buckets[label]
                bucket["rows"] += 1
                bucket["known_installs"] += row["installs"] or 0
                bucket["missing_installs"] += row["installs"] is None
            summary[mode][key] = buckets
    return summary


def report(targets, budgets, previous_id=None, loader=None):
    sizes = {key: up(kib * 1024) for key, kib in budgets.items()}
    hub, local = [], []
    for target in targets:
        (local if target["rank"] is None else hub).append(target)
    hub.sort(key=lambda row: row["rank"])
    old = None
    if previous_id is not None:
        matches = [r for r in hub if r["id"] == previous_id]
        if len(matches) != 1:
            raise ValueError("expected one matching previous Hub ID")
        old = matches[0]
    rows = [scan(r, sizes, old, loader) for r in hub]
    return dict(requested_kib=budgets, rounded_kib={k: v//1024 for k, v in sizes.items()},
                warnings=WARNINGS, install_authorized=False, hub=rows,
                coverage=dict(top10=coverage(rows[:10], sizes),
                              top20=coverage(rows[:20], sizes), catalog=coverage(rows, sizes)),
                local=[scan(r, sizes, old, loader) for r in local])


def bounds(a, b):
    return f"[{a:#x},{b:#x})"


def describe(row, mode):
    print(" ", mode, row["status"], row["evidence"], "starts", row["fits"])
    print("   limits", *row["unknowns"])
    print("   refs", *row["refs"])
    print("   unscreened", *(bounds(*pair) for pair in row["unscreened"]))
    for a, b, reason in row["exclusions"]:
        print("   exclude", bounds(a, b), reason)
    for g in row["gaps"] or []:
        print("   gap", bounds(g["start"], g["end"]), g["kib"], "KiB",
              "largest" if g is row["largest"] else "")
        for key, f in g["fits"].items():
            if f["count"]:
                print(f"     {key} {f['first']:#x}..{f['last']:#x} ({f['count']} starts)")
        for hit in g["warnings"]:
            print("     risk", hit)
    change = row["transition"]
    if change["previous_id"] or change["previous_loader"]:
        print("   transition", change)
    if row.get("provisional"):
        describe(row["provisional"], "provisional")


def display(data):
    print("Top 20 | requested KiB", data["requested_kib"], "rounded", data["rounded_kib"])
    print(*data["warnings"], "install_authorized: false", sep="\n")
    print("Top 10 | provisional | largest contiguous gap | aligned starts across all gaps")
    for row in data["hub"][:10]:
        source = row.get("provisional") or row
        largest = source["largest"]
        label = "largest unknown" if source["fits"] is None else "no remaining sectors"
        if largest:
            label = f"{bounds(largest['start'], largest['end'])} {largest['kib']} KiB"
        print(f"#{row['rank']} {row['id']} {row['version']} installs={row['installs']}",
              label, "starts", source["fits"] if source["fits"] is not None else "UNKNOWN")
        print("   blockers", *source["unknowns"])
    for row in data["hub"][:20]:
        print(f"#{row['rank']} {row['id']} {row['version']} {row['sha256']} installs={row['installs']}")
        describe(row, "strict")
    for group, modes in data["coverage"].items():
        print(group, "| rows / known installs / rows missing installs")
        for mode, sizes in modes.items():
            for key, buckets in sizes.items():
                print(mode, key, *(f"{name}={b['rows']}/{b['known_installs']}/{b['missing_installs']}"
                                   for name, b in buckets.items()))


def previous_loader(value):
    a, size = (int(v, 0) for v in value.split(":"))
    return sectors(a, a + size)


def main():
    from gap_inputs import targets

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slim-kib", type=int, default=32)
    parser.add_argument("--full-kib", type=int, default=64)
    parser.add_argument("--previous-id")
    parser.add_argument("--previous-loader", type=previous_loader, metavar="START:SIZE")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if min(args.slim_kib, args.full_kib) <= 0:
        parser.error("budgets must be positive")
    try:
        data = report(targets(), dict(slim=args.slim_kib, full=args.full_kib, extended=80),
                      args.previous_id, args.previous_loader)
    except ValueError as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        display(data)


if __name__ == "__main__":
    main()
