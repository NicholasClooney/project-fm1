"""Fail when Git tracks or stages a file this experiment must keep local.

Keep recordings, other audio except the t1 simulator bass, and pickles local.
Run before every commit, from experiments/stone-age-decode:

    python3 -I tools/check_git_exclusions.py

Stdlib only. Checks tracked and staged paths, so it also catches `git add -f`.
"""
import fnmatch
import subprocess
import sys

# Matched against the path relative to this experiment's folder.
FORBIDDEN = [
    "*.flac", "*.wav", "*.ogg", "*.mp3", "*.aiff", "*.m4a",
    "*.aif", "*.aac", "*.opus", "*.wma", "*.caf", "*.pkl", "*.midi",
    "handover/work_audio/*",
    "scratch/*", "work/*", "*/scratch/*", "*/work/*",
]
ALLOWED = [
    "handover/work_audio/.gitignore",
    "handover/work_audio/README.txt",
    "handover/work_audio/synth_only_t1_fm1_bass_v3_5.flac",
]
# The two files the handover guide names as game audio; also caught by name
# wherever they are copied to.
GAME_AUDIO_NAMES = ["GAME_AUDIO_*", "drums4.*", "t0_b2_drums.*"]


def forbidden(path):
    """True when `path` (relative to the experiment folder) must not be in Git."""
    if path in ALLOWED:
        return False
    name = path.rsplit("/", 1)[-1]
    if any(fnmatch.fnmatch(name, pattern) for pattern in GAME_AUDIO_NAMES):
        return True
    return any(fnmatch.fnmatch(path.lower(), pattern) for pattern in FORBIDDEN)


def git_paths():
    """Tracked plus staged paths below the current folder, relative to it."""
    out = subprocess.check_output(["git", "ls-files", "-z"], text=True)
    return out.split("\0")[:-1]


def main():
    bad = [path for path in git_paths() if forbidden(path)]
    for path in bad:
        print(f"must not be in Git: {path}")
    if bad:
        return 1
    print("ok: no excluded path is tracked or staged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
