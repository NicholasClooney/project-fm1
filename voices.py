"""155-byte DX7 VCED voices shared by the Mac emulator and the FM1 loader.

Run `python voices.py` to rewrite the files in voices/. The organ files come
from organ.py (the FM1 RAM voices); bass, lead and pad are placeholders built
with the same layout. `engine.py --voice-file voices/bass.vced` sends a file to
the FM1 through organ.load_vced.
"""
from pathlib import Path

import organ

DIR = Path(__file__).with_name("voices")

DEEP_ORGAN = organ.DRAWBARS
ORGAN_FILES = ("deep-organ", "organ-darker", "organ-reedier")  # organ.VARIANTS order
PLACEHOLDERS = {
    "bass": (b"ORGAN BASS", ((0, 90, 7), (1, 70, 7), (1, 20, 8), (2, 0, 6), (3, 0, 7), (4, 0, 8))),
    "lead": (b"ORGAN LEAD", ((0, 0, 7), (1, 70, 7), (1, 80, 8), (2, 85, 6), (3, 75, 7), (4, 60, 8))),
    "pad": (b"SOFT PAD  ", ((0, 60, 7), (1, 80, 7), (1, 50, 8), (2, 30, 6), (3, 0, 7), (4, 0, 8))),
}


def from_edits(messages):
    data = bytearray(155)
    for message in messages:
        data[message[3] * 128 + message[4]] = message[5]
    return bytes(data)


def files():
    """Map file stem to the 155 bytes it holds."""
    out = {stem: from_edits(organ.organ_edits(i)) for i, stem in enumerate(ORGAN_FILES)}
    for stem, (name, drawbars) in PLACEHOLDERS.items():
        out[stem] = from_edits(organ.voice_edits(drawbars, 0, name))
    return out


def load(name):
    """Return the 155 bytes of voices/<name>.vced."""
    data = (DIR / f"{name}.vced").read_bytes()
    if len(data) != 155:
        raise ValueError(f"{name}.vced is {len(data)} bytes, expected 155")
    return data


def main():
    DIR.mkdir(exist_ok=True)
    for stem, data in files().items():
        (DIR / f"{stem}.vced").write_bytes(data)


if __name__ == "__main__":
    main()
