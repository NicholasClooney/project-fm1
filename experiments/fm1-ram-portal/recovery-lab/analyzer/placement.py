"""Offline Hub batch screen. VM length is only a geometric upper bound."""
import json

from gap_inputs import targets
from gaps import down, gap, scan, up

SIZES = {"raw": 88 * 1024, "compressed_probe": 52 * 1024}


def classify(counts):
    if counts is None:
        return "unknown"
    if counts["raw"]:
        return "both"
    return "compression_only" if counts["compressed_probe"] else "neither"


def assess(target):
    vm = target.get("vm")
    geometry = None
    if vm and up(vm[0]) < down(vm[1]):
        geometry = gap(up(vm[0]), down(vm[1]), SIZES, [])
    review = scan(target, SIZES)["provisional"]
    return dict(id=target["id"], version=target["version"], rank=target["rank"],
                installs=target["installs"], vm=vm,
                vm_capacity=classify(geometry and {
                    k: f["count"] for k, f in geometry["fits"].items()}),
                source_windows=classify(review and review["fits"]),
                review=review, refs=target["refs"], unknowns=target["unknowns"],
                support="UNSUPPORTED", install_authorized=False)


def batch(inputs):
    packages = {}
    totals = {}
    for target in inputs:
        if target["rank"] is None:
            continue
        row = assess(target)
        digest = target["sha256"]
        packages.setdefault(digest, []).append(row)
        for layer in ("vm_capacity", "source_windows"):
            groups = totals.setdefault(layer, {})
            bucket = groups.setdefault(row[layer], dict(ids=0, hashes=set(), installs=0, missing=0))
            bucket["ids"] += 1
            bucket["hashes"].add(digest)
            if row["installs"] is None:
                bucket["missing"] += 1
            else:
                bucket["installs"] += row["installs"]
    for groups in totals.values():
        for bucket in groups.values():
            bucket["hashes"] = len(bucket["hashes"])
    return dict(bytes=SIZES, summary=totals, by_sha256=packages, install_authorized=False)


if __name__ == "__main__":
    print(json.dumps(batch(targets()), ensure_ascii=False, indent=2))
