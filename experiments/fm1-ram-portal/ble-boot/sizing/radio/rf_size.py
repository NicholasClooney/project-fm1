"""Offline RF sizing with the M45 link and M46 official encoder."""
import os
from pathlib import Path
import shutil
import sys
import tempfile

import measure
from rf_trace import transform


def run(source, cases):
    tools = Path(os.environ["TOOLCHAIN"]).resolve() / "bin"
    os.environ.update(FM1B_TOOLCHAIN="open", FM1B_OPEN_TC=str(tools), JIELI_TOOLCHAIN=str(tools.parent))
    measure.prepare_decoder()
    bare = "gatt-log-small-bare"
    print("case display stage0 raw packed flash_over scratch_over init_end ram_end ram_over")
    for case in cases:
        with tempfile.TemporaryDirectory(dir="scratch") as tmp:
            work = Path(tmp).resolve()
            tree = source
            if case != "base":
                tree = work / "input"
                shutil.copytree(source, tree, ignore=shutil.ignore_patterns(".git", ".toolchain", "__pycache__"))
                transform(tree, case)
            obj = measure.compile_radio(work, tree, set(bare.split("-")))
            for strip in (False, True):
                name = "with-strip" if strip else bare
                boot = measure.prepare_strip(work) if strip else Path("scratch/B")
                s0, init, end, total = measure.measure(name, obj, tools, boot, encoder=os.environ["UPKR"])
                print(case, name, s0, init - 0x1c02000, total, total - 16112,
                      total - s0 - 16172, hex(init), hex(end), end - 0x1c09300, flush=True)
                if s0 != 2516 or (case == "base" and total != (21061 if strip else 20645)):
                    raise ValueError("baseline drift")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), sys.argv[2:] or ["base"])
