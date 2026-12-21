"""Pack every build in scratch/m80 (each a directory with wifi.app, from wifi/m80-size/build_variant.py) and print
the size table: app, packed file, saving, and the app's .bss.

    TOOLCHAIN=... python3 -B wifi/m80-size/compress/matrix.py [DIR ...]

Writes scratch/m80/sfx/<dir name>/sfx.app and matrix.json. Slow part is `upkr -9` (about 20 s per image).
"""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path("scratch/m80")


def main():
    dirs = [Path(a) for a in sys.argv[1:]] or sorted(p for p in ROOT.iterdir() if (p / "wifi.app").is_file())
    rows = []
    for d in dirs:
        meta = json.loads((d / "result.json").read_text())
        out = ROOT / "sfx" / d.name
        text = subprocess.check_output([sys.executable, "-B", "wifi/m80-size/compress/pack.py", d / "wifi.app",
                                       "--out", out], text=True)
        packed = int(text.split("= file ")[1].split()[0])
        rows.append(dict(name=d.name, app=meta["app"], file=packed, bss=meta["bss"], pack=int(text.split("pack ")[1].split()[0]),
                         sha256=text.split("sha256 ")[1].split()[0]))
        print(f"{d.name[-60:]:60} {meta['app']:>7} -> {packed:>7}  (-{meta['app'] - packed})", flush=True)
    (ROOT / "matrix.json").write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main()
