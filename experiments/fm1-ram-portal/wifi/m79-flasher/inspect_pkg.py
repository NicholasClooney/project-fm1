"""Check a Tidepool Sleep 3 .fwsc on the host before uploading it, and print what the flasher
will see: identity, the one flash.bin member, the sector plan and the package SHA-256.

    python3 -B wifi/m79-flasher/inspect_pkg.py PACKAGE.fwsc [--allow-unknown] [--json]

Reuses tools/fwsc.py (m-bootloader) for the container and the analyzer's profiles.json for the
known-good SHA-256. The device repeats every check itself; this only saves a failed upload.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path("wifi/m-apps/m-bootloader/tools").resolve()))
import fwsc  # noqa: E402

PROFILES = Path("recovery/lab/analyzer/profiles.json")
IDENTITY = "FM-1_015"
TARGET = (0x4000, 0x93000)       # written range
BOOT = (0x0, 0x4000)             # never written
FLASHER_SLOT = (0xB9000, 0xD9000)  # the flasher's own slot, never written
SECTOR = 4096
FIRST_FILE = 0x400


def known_sha():
    return {p["fwsc_sha256"]: p["name"] for p in json.loads(PROFILES.read_text())
            if p.get("fwsc_sha256")}


def inspect(raw, allow_unknown=False):
    identity, prefix, image = fwsc.unweave(raw)
    if identity != IDENTITY:
        raise ValueError(f"identity {identity!r}, expected {IDENTITY!r}")
    members = fwsc.entries(image)
    if [m["name"] for m in members] != ["flash.bin"]:
        raise ValueError("expected exactly one member, flash.bin")
    member = members[0]
    if member["type"] != 0 or (member["offset"], member["size"]) != (FIRST_FILE, TARGET[1]):
        raise ValueError("flash.bin must be raw, at 0x400, ending at 0x93000")
    digest = hashlib.sha256(raw).hexdigest()
    name = known_sha().get(digest)
    if name is None and not allow_unknown:
        raise ValueError(f"SHA-256 {digest} is not a known package (use --allow-unknown to proceed)")
    first = FIRST_FILE + prefix + TARGET[0]  # file offset of the first written sector
    return dict(identity=identity, sha256=digest, known=name, bytes=len(raw),
                first=first, count=(TARGET[1] - TARGET[0]) // SECTOR,
                write=list(map(hex, TARGET)), never=[list(map(hex, BOOT)), list(map(hex, FLASHER_SLOT))])


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("package", type=Path)
    parser.add_argument("--allow-unknown", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        report = inspect(args.package.read_bytes(), args.allow_unknown)
    except (ValueError, OSError) as error:
        raise SystemExit(f"Rejected: {error}")
    print(json.dumps(report, indent=2) if args.json else
          "\n".join(f"{k}: {v}" for k, v in report.items()))


if __name__ == "__main__":
    main()
