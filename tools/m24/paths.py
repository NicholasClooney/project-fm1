"""Where the git-ignored data lives (shared with M23-1) and where M24 writes. Importing has no side effects.

Inputs sit in the main checkout's `scratch/`; outputs go to `scratch/m24-out/` (git-ignored) or `$M24_OUT`."""
import os
from pathlib import Path

from tools.m23_1 import paths as p1

SR_FILE = 22050     # the source tracks
OFFSET_CLIP = 0.089  # the Marinas clip starts this far into the track (m23-1 blind-listening notes)


def scratch():
    return p1.scratch()


def out_root():
    env = os.environ.get("M24_OUT")
    return Path(env) if env else scratch() / "m24-out"


def track(name):
    return scratch() / "marinas-lab" / "bgm80" / name


def m23_out():
    return p1.out_root()
