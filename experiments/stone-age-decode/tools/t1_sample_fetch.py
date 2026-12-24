"""Fetch the freely licensed SoundFonts that t1's sample drum kit plays.

    python -I tools/t1_sample_fetch.py [folder]

Downloads each bank and its license text into scratch/t1-sample-banks/ (or
the given folder) and checks the SHA-256 of the bank. A file that is already
there with the right hash is kept. The banks are large and stay out of Git.
"""
import hashlib
import subprocess
import sys
from pathlib import Path

BANKS = (
    dict(
        name="MuseScore_General.sf3",
        url="https://ftp.osuosl.org/pub/musescore/soundfont/MuseScore_General/MuseScore_General.sf3",
        sha256="5b85b6c2c61d10b2b91cddd41efcce7b25cd31c8271d511c73afafbef20b6fa3",
        license="MuseScore_General_License.md",
        license_url="https://ftp.osuosl.org/pub/musescore/soundfont/MuseScore_General/MuseScore_General_License.md",
        terms="MIT license (FluidR3 by Frank Wen, adapted by S. Christian Collins and others)",
    ),
    dict(
        name="GeneralUser-GS.sf2",
        url="https://raw.githubusercontent.com/mrbumpy409/GeneralUser-GS/main/GeneralUser-GS.sf2",
        sha256="9575028c7a1f589f5770fccc8cff2734566af40cd26ed836944e9a5152688cfe",
        license="GeneralUser-GS_LICENSE.txt",
        license_url="https://raw.githubusercontent.com/mrbumpy409/GeneralUser-GS/main/documentation/LICENSE.txt",
        terms="GeneralUser GS License v2.0 by S. Christian Collins (free for any use, also commercial)",
    ),
)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch(url, path):
    """Download with curl, which uses the system's certificates."""
    part = Path(str(path) + ".part")
    subprocess.run(["curl", "-fsSL", "--max-time", "600", "-o", str(part), url], check=True)
    part.replace(path)


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "scratch/t1-sample-banks")
    folder.mkdir(parents=True, exist_ok=True)
    for b in BANKS:
        path = folder / b["name"]
        if not (path.exists() and sha256(path) == b["sha256"]):
            print("fetching", b["url"])
            fetch(b["url"], path)
        got = sha256(path)
        if got != b["sha256"]:
            sys.exit("%s: SHA-256 %s, expected %s. The upstream file changed: do not use it." % (path, got, b["sha256"]))
        if not (folder / b["license"]).exists():
            fetch(b["license_url"], folder / b["license"])
        print("ok  %s  (%s)" % (path, b["terms"]))


if __name__ == "__main__":
    main()
