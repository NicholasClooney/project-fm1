# SPDX-License-Identifier: MIT
"""Build and run the e2e rehearsal in temporary storage. Run from experiments/fm1-ram-portal/.

    python3 -B wifi/sim-flasher-e2e/run.py          # sampled power cuts
    E2E_FULL=1 python3 -B wifi/sim-flasher-e2e/run.py   # every mutating operation
"""
import subprocess
import sys
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp:
    binary = Path(tmp) / "e2e"
    subprocess.run(["rustc", "--edition=2024", "-O", "--test", "wifi/sim-flasher-e2e/e2e.rs",
                    "-o", binary], check=True)
    sys.exit(subprocess.run([binary, *sys.argv[1:]]).returncode)
