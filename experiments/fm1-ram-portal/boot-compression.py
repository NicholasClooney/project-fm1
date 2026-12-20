"""Check MBL B sizing files under scratch/ (see docs/research/boot-compression.md)."""
import bz2
import hashlib
import lzma
from pathlib import Path
import struct
import subprocess
import sys
import zlib

ROOT = Path("scratch")
sys.path.insert(0, str(ROOT / "B/tools"))
from pack_stage1 import call_filter

REQUIRED = set("""boot_main rx_loop ble_start ble_poll fm1_ble_rf_exec
ble_wl82_rx_irq ble_wl82_event_irq ll_ctrl att_send br frames bytes_seen""".split())


def undo_calls(data):
    out = bytearray(data)
    i = 0
    while i + 4 <= len(out):
        if out[i:i+2] == b"\xbf\xea":
            value, = struct.unpack_from("<H", out, i + 2)
            struct.pack_into("<H", out, i + 2, (value - i // 2) & 65535)
            i += 4
        else:
            i += 2
    return bytes(out)


def host(raw):
    data = call_filter(raw)
    encoder = zlib.compressobj(9, wbits=-15)
    filters = [dict(id=lzma.FILTER_LZMA1, preset=9 | lzma.PRESET_EXTREME,
                    dict_size=32768, lc=2, lp=1, pb=1)]
    for name, stream, decode in [
        ("deflate", encoder.compress(data) + encoder.flush(),
         lambda b: zlib.decompress(b, -15)),
        ("bzip2", bz2.compress(data, 9), bz2.decompress),
        ("lzma1", lzma.compress(data, lzma.FORMAT_RAW, filters=filters),
         lambda b: lzma.decompress(b, lzma.FORMAT_RAW, filters=filters)),
    ]:
        if undo_calls(decode(stream)) != raw:
            raise ValueError(name)
        print(name, len(stream), "stream only")


def main():
    stage0 = (ROOT / "B/build/fm1/stage0.bin").stat().st_size
    raw = (ROOT / "B.bin").read_bytes()
    if stage0 != 2516 or hashlib.sha256(raw).hexdigest() != (
        "2b0553461a7473f10e195c758d4e4f09591dc1e64444e249857280a2edcaf759"
    ):
        raise ValueError("wrong B baseline")
    host(raw)
    print("build raw pack total flash-over scratch-over ram-over")
    for build, pack in [("B", "B"), ("B", "nine"), ("Os", "Os"), ("fold", "fold")]:
        source = ROOT / (build + ".bin")
        packed = ROOT / (pack + ".pack")
        rows = (ROOT / (build + ".map")).read_text().splitlines()
        missing = REQUIRED - {line.split()[-1] for line in rows if line.strip()}
        if missing:
            raise ValueError(missing)
        end = next(int(line.split()[0], 16) for line in rows if "__ram_end =" in line)
        subprocess.run([ROOT / "B/build/upkr-test", packed, source], check=True)
        size = packed.stat().st_size
        total = stage0 + size
        print(pack, source.stat().st_size, size, total, total - 16112,
              size - 0x3f2c, end - 0x1c09300)


if __name__ == "__main__":
    main()
