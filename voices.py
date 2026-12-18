"""155-byte DX7 VCED voices shared by the Mac emulator and the FM1 loader.

Run `python voices.py` to rewrite the files in voices/. The deep organ matches
tools/fm1_organ.py; the others are placeholders with the same layout.
"""
from pathlib import Path

DIR = Path(__file__).with_name("voices")

# OP6 .. OP1: coarse ratio (0 means 1/2), level, detune.
DEEP_ORGAN = ((0, 74, 7), (1, 80, 7), (1, 69, 8), (2, 70, 6), (3, 61, 7), (4, 55, 8))
VOICES = {
    "deep-organ": ("DEEP ORGAN", DEEP_ORGAN),
    "bass": ("ORGAN BASS", ((0, 90, 7), (1, 70, 7), (1, 20, 8), (2, 0, 6), (3, 0, 7), (4, 0, 8))),
    "lead": ("ORGAN LEAD", ((0, 0, 7), (1, 70, 7), (1, 80, 8), (2, 85, 6), (3, 75, 7), (4, 60, 8))),
    "pad": ("SOFT PAD", ((0, 60, 7), (1, 80, 7), (1, 50, 8), (2, 30, 6), (3, 0, 7), (4, 0, 8))),
}


def build(name, drawbars):
    data = bytearray()
    for coarse, level, detune in drawbars:
        data += bytes((94, 99, 99, 80, 99, 99, 99, 0, 50, 0, 0, 0, 0, 0, 0, 2,
                       level, 0, coarse, 0, detune))
    data += bytes((99, 99, 99, 99, 50, 50, 50, 50, 31, 0, 1, 35, 0, 0, 0, 0, 0, 0, 24))
    data += name.ljust(10).encode("ascii")
    assert len(data) == 155 and max(data) < 128
    return bytes(data)


def load(name):
    """Return the 155 bytes of voices/<name>.vced."""
    data = (DIR / f"{name}.vced").read_bytes()
    if len(data) != 155:
        raise ValueError(f"{name}.vced is {len(data)} bytes, expected 155")
    return data


def main():
    DIR.mkdir(exist_ok=True)
    for key, (name, bars) in VOICES.items():
        (DIR / f"{key}.vced").write_bytes(build(name, bars))


if __name__ == "__main__":
    main()
