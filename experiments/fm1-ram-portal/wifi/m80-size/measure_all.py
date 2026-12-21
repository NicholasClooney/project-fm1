"""Build every single variant (and given combos) for both modes, in parallel batches, and print a table.
    python3 -B wifi/m80-size/measure_all.py [--combo a,b ...]
Writes scratch/m80/summary.json. Needs TOOLCHAIN and PI32V2_RUST."""
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path("wifi/m80-size").resolve()))
import variants  # noqa: E402


def run(names, write):
    label = ("+".join(names) or "default") + ("-write" if write else "-dry")
    cmd = [sys.executable, "-B", "wifi/m80-size/build_variant.py"] + (["--opt", ",".join(names)] if names else []) + (["--write"] if write else [])
    return label, subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def main():
    combos = [a.split(",") for a in sys.argv[sys.argv.index("--combo") + 1:]] if "--combo" in sys.argv else []
    only = [[n] for n in sorted(variants.VARIANTS)] if "--combo" not in sys.argv else []
    if "--only" in sys.argv:
        only = [[n] for n in sys.argv[sys.argv.index("--only") + 1].split(",")]
    jobs = ([] if "--only" in sys.argv or combos else [[]]) + only + combos
    rows = {}
    pending = [(j, w) for j in jobs for w in (True, False)]
    while pending:
        batch, pending = pending[:4], pending[4:]
        procs = [run(j, w) for j, w in batch]
        for label, p in procs:
            out, err = p.communicate()
            line = [l for l in out.splitlines() if l.startswith(label)]
            rows[label] = json.loads(line[0].split(" ", 1)[1]) if line else {"error": err.strip().splitlines()[-1:]}
            print(label, rows[label], flush=True)
    out = Path("scratch/m80/summary.json")
    old = json.loads(out.read_text()) if out.exists() else {}
    old.update(rows)
    out.write_text(json.dumps(old, indent=1))


if __name__ == "__main__":
    main()
