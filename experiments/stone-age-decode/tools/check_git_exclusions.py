"""Fail when Git tracks or stages a file this experiment must keep local.

The repository is public. Audio, MIDI, note lists and the drum cuts from the
game recording stay out of Git (docs/technical/git-exclusions.md). Run before
every commit, from experiments/stone-age-decode:

    python3 -I tools/check_git_exclusions.py

Stdlib only. Checks tracked and staged paths, so it also catches `git add -f`.
"""
import fnmatch
import subprocess
import sys

# Matched against the path relative to this experiment's folder.
FORBIDDEN = [
    "*.flac", "*.wav", "*.ogg", "*.mp3", "*.aiff", "*.m4a",
    "*.mid", "*.midi", "*.syx", "*.pkl",
    "handover/midi/*",
    "handover/notes/*",
    "handover/settings/t0_v1_notes_full.json",
    "handover/settings/t0/notes_*.json",
    "handover/settings/t0/cand_*.json",
    "handover/settings/t0/onsets_*.json",
    "handover/settings/t0/leadscan_*.json",
    "handover/work_audio/*",
    "scratch/*", "work/*",
]
ALLOWED = ["handover/work_audio/.gitignore", "handover/work_audio/README.txt"]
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
    return any(fnmatch.fnmatch(path, pattern) for pattern in FORBIDDEN)


def git_paths():
    """Tracked plus staged paths below the current folder, relative to it."""
    paths = set()
    for args in (["ls-files"], ["diff", "--cached", "--name-only", "--relative"]):
        out = subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout
        paths.update(line for line in out.splitlines() if line)
    return sorted(paths)


def main():
    bad = [path for path in git_paths() if forbidden(path)]
    for path in bad:
        print(f"must not be in Git: {path}")
    if bad:
        return 1
    print("ok: no audio, MIDI, note list or game-derived file is tracked or staged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
