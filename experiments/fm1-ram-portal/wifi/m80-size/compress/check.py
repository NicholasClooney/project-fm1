"""Offline checks for the self-extracting packer (M80). From the experiment root:

    python3 -B wifi/m80-size/compress/check.py             # host only: CRC, call filter, unpacker round trip
    TOOLCHAIN=... python3 -B wifi/m80-size/compress/check.py   # also links the stub for PI32v2 on a synthetic app

Needs `upkr` (scratch/m80/official/bin/upkr or UPKR) and a host `cc`; skips what it lacks and says so.
"""
import os
from pathlib import Path
import random
import struct
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).parent))
import measure  # noqa: E402
import pack  # noqa: E402


def synthetic_app():
    """Not real bytes: a repetitive, partly random body and a valid trailer (APP1, FM-1, format 1)."""
    rng = random.Random(1)
    body = bytearray()
    while len(body) < 6000:
        body += bytes(rng.randrange(256) for _ in range(rng.randrange(1, 40)))
        body += bytes([0xBF, 0xEA, rng.randrange(256), 0]) * rng.randrange(1, 4)
        body += body[rng.randrange(len(body)):][:rng.randrange(4, 60)] if body else b""
        body += bytes(rng.randrange(1, 30))
    return bytes(body) + b"APP1" + struct.pack("<HBB", pack.crc16(bytes(body)), 1, 1)


def main():
    assert pack.crc16(b"123456789") == 0x31C3
    app = synthetic_app()
    payload, board, fmt = pack.split(app)
    assert (board, fmt) == (1, 1)
    for bad in (app[:-1] + b"\x00", b"x" + app[1:-8] + app[-8:], app[:-8] + b"APP2" + app[-4:]):
        try:
            pack.split(bad)
        except ValueError:
            continue
        raise SystemExit("a corrupt app was accepted")
    assert measure.call_unfilter(measure.call_filter(payload)) == payload
    tool = os.environ.get("UPKR", "scratch/m80/official/bin/upkr")
    if not Path(tool).is_file():
        print("host checks passed; upkr missing, unpacker and link checks skipped")
        return
    stream = pack.upkr(payload, tool)
    with tempfile.TemporaryDirectory() as d:
        assert pack.host_unpack(stream, len(payload), Path(d)) == payload
    print("unpacker round trip on the host passed")
    if "TOOLCHAIN" not in os.environ:
        print("TOOLCHAIN not set: PI32v2 link check skipped")
        return
    llvm = Path(os.environ["TOOLCHAIN"]).resolve()
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)
        code, sfx = pack.build(stream, out, llvm, board, fmt)
        assert sfx[-8:-4] == b"APP1" and struct.unpack_from("<H", sfx, len(sfx) - 4)[0] == pack.crc16(sfx[:-8])
        assert len(sfx) < len(app) + 400
    print(f"stub links for PI32v2: {len(sfx)} B file for a {len(app)} B synthetic app")


if __name__ == "__main__":
    main()
