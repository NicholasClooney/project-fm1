"""Check a Tidepool Sleep 3 .fwsc (the real container: FM-1_<id>, flash.bin and an ota.bin never written) on the host before uploading it, and print what the flasher
will see: identity, the one flash.bin member, the sector plan and the package SHA-256.

    python3 -B wifi/m79-flasher/inspect_pkg.py PACKAGE.fwsc [--allow-unknown] [--json]

Reuses tools/fwsc.py (m-bootloader) for the container and the analyzer's profiles.json for the
known-good SHA-256. The device repeats every check itself; this only saves a failed upload.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
import sys

sys.path.insert(0, str(Path("wifi/m-apps/m-bootloader/tools").resolve()))
import fwsc  # noqa: E402

PROFILES = Path("recovery/lab/analyzer/profiles.json")
IDENTITY = re.compile(r"FM-1_[0-9]{1,6}")  # any FM-1 firmware id, as engine.rs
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
    if not IDENTITY.fullmatch(identity) or prefix != 20:
        raise ValueError(f"identity {identity!r} is not FM-1_<digits> with a 20-block prefix")
    members = fwsc.entries(image)
    names = [m["name"] for m in members]
    if names not in (["flash.bin"], ["flash.bin", "ota.bin"]):
        raise ValueError("expected flash.bin, optionally followed by ota.bin")
    member = members[0]
    if member["type"] != 0 or (member["offset"], member["size"]) != (FIRST_FILE, TARGET[1]):
        raise ValueError("flash.bin must be raw, at 0x400, ending at 0x93000")
    if len(members) == 2:
        ota = members[1]
        if (ota["type"], ota["offset"]) != (0x64, FIRST_FILE + TARGET[1]) or not 0 < ota["size"] <= 0x20000:
            raise ValueError("ota.bin must be type 0x64 directly after flash.bin")
        if fwsc.crc16(image[ota["offset"]:ota["offset"] + ota["size"]]) != ota["crc"]:
            raise ValueError("ota.bin CRC mismatch")
    if len(image) != FIRST_FILE + TARGET[1] + (members[1]["size"] if len(members) == 2 else 0):
        raise ValueError("image length does not end with the last member")
    digest = hashlib.sha256(raw).hexdigest()
    name = known_sha().get(digest)
    if name is None and not allow_unknown:
        raise ValueError(f"SHA-256 {digest} is not a known package (use --allow-unknown to proceed)")
    first = FIRST_FILE + prefix + TARGET[0]  # file offset of the first written sector
    return dict(identity=identity, members=names, sha256=digest, known=name, bytes=len(raw),
                first=first, count=(TARGET[1] - TARGET[0]) // SECTOR,
                write=list(map(hex, TARGET)), never=[list(map(hex, BOOT)), list(map(hex, FLASHER_SLOT))])


def facts(raw):
    """What the package really contains, without judging it (for explaining a rejection)."""
    identity, prefix, image = fwsc.unweave(raw)
    return dict(identity=identity, prefix=prefix, bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(), known=known_sha().get(hashlib.sha256(raw).hexdigest()),
                members=[(m["name"], m["type"], hex(m["offset"]), hex(m["size"])) for m in fwsc.entries(image)])


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("package", type=Path)
    parser.add_argument("--allow-unknown", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        report = inspect(args.package.read_bytes(), args.allow_unknown)
    except (ValueError, OSError) as error:
        try:
            detail = "\n" + "\n".join(f"  {k}: {v}" for k, v in facts(args.package.read_bytes()).items())
        except Exception:  # noqa: BLE001 - not a package at all
            detail = ""
        raise SystemExit(f"Rejected: {error}{detail}")
    print(json.dumps(report, indent=2) if args.json else
          "\n".join(f"{k}: {v}" for k, v in report.items()))


if __name__ == "__main__":
    main()
