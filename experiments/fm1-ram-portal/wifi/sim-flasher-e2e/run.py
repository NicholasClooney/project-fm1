# SPDX-License-Identifier: MIT
"""Build and run the e2e rehearsals in temporary storage. Run from experiments/fm1-ram-portal/.

    python3 -B wifi/sim-flasher-e2e/run.py          # base sim, then the M81 keep sim; sampled power cuts
    E2E_FULL=1 python3 -B wifi/sim-flasher-e2e/run.py   # every mutating operation
    python3 -B wifi/sim-flasher-e2e/run.py keep [FILTER...]   # only e2e_keep.rs (or `base` for e2e.rs)

The keep sim (UNPACKED keep variant, M81) needs a placement table: this script copies
recovery/hub/report/placements.json with one entry's hash swapped for the synthetic package's, so
the sim's flash writes go through the real `keep_table.py` output. Needs node for the USB MIDI part.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

args = sys.argv[1:]
which = args.pop(0) if args and args[0] in ("base", "keep") else "all"
here = Path("wifi/sim-flasher-e2e")


def rustc(test, out, env=None):
    subprocess.run(["rustc", "--edition=2024", "-O", "--test", test, "-o", out], check=True,
                   env={**os.environ, **(env or {})})


def keep_inputs(tmp):
    """placements.json with the synthetic package placed, its table, and an unsupported hash."""
    package = subprocess.run([sys.executable, "-B", "wifi/m79-flasher/fixture_real.py"],
                             check=True, capture_output=True).stdout
    table = json.load(open("recovery/hub/report/placements.json"))
    placed = next(v for v in table["versions"] if v["unpacked"]["status"] == "ok")
    placed["sha256"] = hashlib.sha256(package).hexdigest()
    unsupported = next(v for v in table["versions"] if v["unpacked"]["status"] != "ok")
    path = tmp / "placements.json"
    path.write_text(json.dumps(table))
    rs = tmp / "keep_table.rs"
    rs.write_text(subprocess.run([sys.executable, "-B", "wifi/m79-flasher/keep_table.py", path, "unpacked"],
                                 check=True, capture_output=True, text=True).stdout)
    return {"E2E_KEEP_TABLE": str(rs.resolve()), "E2E_PLACEMENTS": str(path.resolve()),
            "E2E_UNSUPPORTED_SHA": unsupported["sha256"]}


status = 0
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    if which in ("all", "base"):
        rustc(here / "e2e.rs", tmp / "e2e")
        status = subprocess.run([tmp / "e2e", *args]).returncode
    if status == 0 and which in ("all", "keep"):
        rustc(here / "e2e_keep.rs", tmp / "e2e_keep", keep_inputs(tmp))
        status = subprocess.run([tmp / "e2e_keep", *args]).returncode
sys.exit(status)
