"""Where the git-ignored data lives, found the same way from the main checkout or any worktree.

The data (`scratch/marinas-lab`, `scratch/m23-1-out`, ...) sits in `experiments/stone-age-fm/scratch/` or in a parent checkout's `scratch/`. Worktrees
live under its `scratch/`, so walking up from this file (then from the working directory) finds it.
Importing this module has no side effects; `M23_1_OUT` overrides the output root."""
import os
from pathlib import Path

MARKER = "scratch/marinas-lab"
REPO = Path(__file__).resolve().parents[2]   # this checkout (main or a worktree)


def find_root(strict=False):
    """The checkout that holds `scratch/marinas-lab`. If none is found: SystemExit when strict, else this checkout."""
    for start in (Path(__file__).resolve(), Path.cwd().resolve()):
        for d in start.parents if start.is_file() else (start, *start.parents):
            if (d / MARKER).exists():
                return d
    if strict:
        raise SystemExit("main checkout with scratch/marinas-lab not found")
    return REPO


def scratch():
    return find_root() / "scratch"


def out_root():
    """`scratch/m23-1-out` (git-ignored outputs), or `$M23_1_OUT`."""
    env = os.environ.get("M23_1_OUT")
    return Path(env) if env else scratch() / "m23-1-out"
