"""Read the FM1 V15 factory DX7 bank from the vendor's open source (read-only text, nothing from that repo is run).

Source: https://github.com/m-vave/fm1_open, file app/fm_factory.inc ("M-VAVE original V15 factory DX7 bank",
Apache-2.0, extracted without parameter or ordering changes from the V15 recovery image). The file holds
`factory_packed[]`, a byte-oriented LZ stream that expands to 128 DX7 packed voices (VMEM, 128 bytes each).
The file header pins the SHA-256 of the expanded VMEM; `decode` checks it. Stream (from app/fm_factory.c):
a byte < 128 is a literal; otherwise token-128+3 bytes are copied from `distance` bytes back, where
distance = next byte & 127, plus (the byte after that) << 7 when the next byte has bit 7 set.
`unpack_voice` turns a VMEM voice into the 155-byte VCED the search and the emulator use.

    uv run python -m axes.factory_bank FM_FACTORY_INC OUT_DIR   # writes OUT_DIR/NNN-NAME.vced and README.md
"""
import argparse
import hashlib
import re
import sys
from pathlib import Path

VOICES = 128
PINNED = re.compile(r"VMEM SHA-256:\s*([0-9a-f]{64})")


def packed_bytes(text):
    body = text[text.index("factory_packed[]"):]
    body = body[body.index("{") + 1:body.index("}")]
    return bytes(int(x) for x in re.findall(r"\d+", body))


def expand(packed):
    out = bytearray()
    at = 0
    while at < len(packed):
        token = packed[at]
        at += 1
        if token < 128:
            out.append(token)
            continue
        low = packed[at]
        at += 1
        distance = low & 127
        if low & 128:
            distance |= packed[at] << 7
            at += 1
        for _ in range(token - 128 + 3):
            out.append(out[-distance])
    return bytes(out)


def decode(text, allow_unpinned=False):
    """(VMEM bytes, pinned sha256). Raises if the pinned hash does not match, or is missing unless allow_unpinned."""
    vmem = expand(packed_bytes(text))
    m = PINNED.search(text)
    if not m and not allow_unpinned:
        raise ValueError("no pinned 'VMEM SHA-256' in the file; pass allow_unpinned to read it anyway")
    if m and hashlib.sha256(vmem).hexdigest() != m.group(1):
        raise ValueError(f"expanded bank sha256 {hashlib.sha256(vmem).hexdigest()} != pinned {m.group(1)}")
    return vmem, (m.group(1) if m else None)


def unpack_voice(v):
    """128-byte DX7 packed voice -> 155-byte VCED (Yamaha DX7 sysex format 9 to format 0)."""
    assert len(v) == 128
    o = bytearray(155)
    for op in range(6):
        p, q = v[op * 17:(op + 1) * 17], o[op * 21:(op + 1) * 21]
        q[0:11] = p[0:11]                      # EG rates and levels, break point, depths
        q[11], q[12] = p[11] & 3, (p[11] >> 2) & 3   # left and right curve
        q[13], q[20] = p[12] & 7, (p[12] >> 3) & 15  # rate scaling, detune
        q[14], q[15] = p[13] & 3, (p[13] >> 2) & 7   # amp mod sens, key velocity sens
        q[16] = p[14]                          # output level
        q[17], q[18] = p[15] & 1, (p[15] >> 1) & 31  # mode, coarse
        q[19] = p[16]                          # fine
        o[op * 21:(op + 1) * 21] = q
    o[126:134] = v[102:110]                    # pitch EG
    o[134] = v[110] & 31                       # algorithm
    o[135], o[136] = v[111] & 7, (v[111] >> 3) & 1  # feedback, oscillator sync
    o[137:141] = v[112:116]                    # LFO speed, delay, pitch depth, amp depth
    o[141], o[142], o[143] = v[116] & 1, (v[116] >> 1) & 7, (v[116] >> 4) & 7  # LFO sync, wave, pitch sens
    o[144] = v[117]                            # transpose
    o[145:155] = v[118:128]                    # name
    return bytes(o)


def name_of(vced):
    return bytes(c if 32 <= c < 127 else 32 for c in vced[145:155]).decode("ascii").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inc", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--commit", default="unknown")
    ap.add_argument("--allow-unpinned", action="store_true", help="read a file that pins no hash")
    a = ap.parse_args()
    text = a.inc.read_text()
    vmem, pinned = decode(text, a.allow_unpinned)
    a.out.mkdir(parents=True, exist_ok=True)
    rows = []
    for i in range(len(vmem) // 128):
        v = unpack_voice(vmem[i * 128:(i + 1) * 128])
        n = name_of(v)
        slug = re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-") or "voice"
        (a.out / f"{i:03d}-{slug}.vced").write_bytes(v)
        rows.append((i, n))
    prov = [
        "# FM1 V15 factory DX7 bank (seed voices)", "",
        "Source: https://github.com/m-vave/fm1_open, `app/fm_factory.inc`, commit " + a.commit + ".",
        "File sha256: " + hashlib.sha256(text.encode()).hexdigest() + ".",
        "Header: M-VAVE original V15 factory DX7 bank, lossless encoding, Apache-2.0, extracted from the bundled V15 recovery image (THIRD_PARTY.md).",
        f"Expanded VMEM sha256 {hashlib.sha256(vmem).hexdigest()} (pinned in the file header: {pinned}), {len(vmem) // 128} voices.",
        "Decoded by `axes/factory_bank.py` (read only; nothing from that repo was built or run).", "",
        "| # | name |", "|---|---|", *[f"| {i} | {n} |" for i, n in rows]]
    (a.out / "README.md").write_text("\n".join(prov) + "\n")
    print(f"{len(rows)} voices, sha256 ok" if pinned else f"{len(rows)} voices, no pinned hash")


if __name__ == "__main__":
    sys.exit(main())
