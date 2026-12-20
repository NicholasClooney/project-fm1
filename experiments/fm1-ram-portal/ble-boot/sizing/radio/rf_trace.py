"""Decode the Sleep3 format-3 capture, keeping byte offsets and replay boundaries."""
from collections import Counter
import re
import sys
from pathlib import Path


def program(path):
    text = path.read_text().split("ble_rf_prog[")[1].split("{")[1].split("}")[0]
    return bytes(int(x, 16) for x in re.findall(r"0x[\da-fA-F]+", text))


def word(data):
    return int.from_bytes(data, "little")


def records(data):
    pc = 0
    while pc < len(data):
        p = data[pc:]
        op = p[0]
        if op < 0x80:
            n = 5
        elif op < 0x8a:
            n = 2 if 0x84 <= op <= 0x87 or op == 0x89 else 3
        elif op == 0x91:
            n = 7 + 4*(p[5]+p[6]) + 2*(p[4]+1)
        elif op == 0x92:
            n = 4 + p[2]*(1+p[3+p[2]])
        else:
            n = {0x8b:3, 0x8c:3, 0x8d:5, 0x8e:5, 0x8f:3, 0x90:2, 0xff:1}[op]
        if len(p) < n:
            raise ValueError(pc)
        yield pc, p[:n]
        pc += n


def encode(data, modes):
    out = bytearray()
    prev = None
    skip = 0
    offsets = {}
    for pc, p in records(data):
        if pc < skip:
            continue
        offsets[pc] = len(out)
        op = p[0]
        if op == 0x90:
            group = p[1]
        if op == 0x8e:
            start, size = word(p[1:3]), word(p[3:])
            p = bytes([0x8e]) + offsets[start].to_bytes(2, "little") + (
                offsets[start+size]-offsets[start]).to_bytes(2, "little")
        if op == 0x92 and "ramp" in modes:
            p = p[:1]
        if "span" in modes and 0x80 <= op <= 0x83 and prev[0] != 0x8b:
            values = bytearray()
            for _, item in records(data[pc:]):
                if item[0] != op or item[1] != p[1] + len(values):
                    break
                values.append(item[2])
            if len(values) >= 6:
                skip = pc + 3*len(values)
                p = bytes([op+0x14, p[1], len(values)]) + values
        raw = p
        if "delta" in modes and group == 6 and op < 64 and prev[0] == op:
            diff = word(prev[1:]) ^ word(p[1:])
            shift = max(0, diff.bit_length()-8)
            if (diff >> shift) << shift == diff:
                p = bytes([64+shift, diff >> shift])
        prev = raw
        out.extend(p)
    return out


RAMP = """
    for (uint32_t i = 0; i < 128; ++i) {
        uint32_t v = (i - 10) * 8;
        if (i) fm1_ble_rf_tick();
        fm1_bbp_win_wr(0, 47, i);
        fm1_ble_rf_tick();
        fm1_bbp_win_wr(0, 43, (uint8_t)(i < 83 ? i - 20 : 63));
        fm1_ble_rf_tick();
        fm1_bbp_win_wr(0, 78, i);
        fm1_ble_rf_tick();
        fm1_bbp_win_wr(0, 84, (uint8_t)v);
        fm1_ble_rf_tick();
        fm1_bbp_win_wr(0, 85, (uint8_t)(v >> 8));
        fm1_ble_rf_tick();
        fm1_bbp_win_wr(0, 47, 128+i);
    }
    return 1;
"""

DELTA = """if (op < 64) {
                a = ble_rf_addr[op];
                raw = fm1_rf_u32(p + pc + 1);
                pc += 5;
            } else {
                raw ^= (uint32_t)p[pc+1] << (op-64);
                pc += 2;
            }
            v = raw;"""


def transform(tree, case):
    import hashlib
    import measure
    chip = tree / "bsp/chip"
    h = chip / "fm1_ble_rf.h"
    table = chip / "ble_rf_tables_v15.h"
    for path, digest in [(h, "73e58bfef7390ace6fcd0f9ab26d02b235a1a4e14510a1f7328283586a774a95"),
                         (table, "3a092990c35760c8535f3bc209b21b8b51422547737882ce2b75422c34184bf8")]:
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(path)
    modes = set(case.split("+"))
    if modes - {"ramp", "delta", "slim", "span", "burst"}:
        raise ValueError(case)
    data = encode(program(table), modes)
    src = table.read_text()
    start = src.index("ble_rf_prog[")
    table.write_text(src[:start] + f"ble_rf_prog[{len(data)}] = {{" +
                     ",".join(map(str, data)) + src[src.index("}", start):])
    if "ramp" in modes:
        measure.body(h, "fm1_ble_rf_wwg", RAMP)
    if "delta" in modes:
        measure.replace(h, "last = 0, v, a,", "last = 0, raw = 0, v, a = 0,")
        measure.replace(h, "a = ble_rf_addr[op];\n            v = fm1_rf_u32(p + pc + 1);", DELTA)
        measure.replace(h, "nt = rmw = 0;\n            pc += 5;", "nt = rmw = 0;")
    if "burst" in modes:
        measure.body(h, "fm1_ble_rf_burst", BURST)
    if "slim" in modes:
        src = h.read_text()
        # Pinned capture has no direct reads or single LUT runs.
        src = src[:src.index("op == 0x89u")] + src[src.index("op == 0x8Bu"):]
        h.write_text(src)
        measure.replace(h, "FM1_RF_BURST_MAX 32u", "FM1_RF_BURST_MAX 16u")
        measure.replace(h, "if (p[pc - 1] < 32u && (FM1_RF_BURST_GROUPS >> p[pc - 1] & 1u))",
                        "if (p[pc - 1] == 5)")
        measure.replace(h, "if (nt < sizeof trim && p[pc + 1] < BLE_RF_NFIELDS)\n"
                        "                trim[nt++] = p[pc + 1];\n            else\n"
                        "                fm1_ble_rf_stat.bad_op = (uint8_t)op;", "trim[nt++] = p[pc + 1];")
    if "span" in modes:
        measure.replace(h, "op == 0x8Bu) {", SPAN + "op == 0x8Bu) {")


SPAN = """(op & 0xFCu) == 0x94u) {
            n = p[pc+2];
            for (i = 0; i < n; ++i) {
                if (i) fm1_ble_rf_tick();
                fm1_bbp_win_wr(op & 3u, p[pc+1]+i, p[pc+3+i]);
            }
            pc += 3+n;
        } else if ("""

BURST = """
    uint32_t a[16], v[16], q = pc, ie;
    const uint8_t *p = ble_rf_prog;
    for (unsigned i = 0; i < 16; ++i) {
        uint32_t start = q;
        while (p[q] == 0x8B) q += 3;
        a[i] = ble_rf_addr[p[q]];
        v[i] = fm1_rf_u32(p+q+1);
        for (; start < q; start += 3)
            v[i] = fm1_rf_field(v[i], p[start+1], rec);
        q += 5;
    }
    fm1_ble_bc.op = fm1_ble_rf_stat.ops + 1u;
    ie = fm1_icfg() & 0x200u;
    fm1_irq_off();
    fm1_rf_burst_run(a, v, 16);
    if (ie) fm1_irq_on();
    fm1_ble_rf_stat.ops += 21;
    fm1_ble_rf_stat.trims += 5;
    fm1_ble_rf_stat.burst = 16;
    return q;
"""


def profile(data):
    """Count literal destinations. Rewrites are potential side effects, never dead stores."""
    sizes, stats, previous = Counter(), {}, {}
    iq = {(2, e) for e in (*range(4, 10), 97, 98)} | {(3, e) for e in range(9, 13)}
    last = None

    def visit(block, group=None):
        nonlocal last
        for pc, p in records(block):
            op = p[0]
            if op == 0x90:
                group = p[1]
                stats[group] = Counter()
            if block is data:
                sizes[group] += len(p)
            row = stats[group]

            def write(key, value):
                nonlocal last
                row[key[0]] += 1
                row["rewrite"] += key in previous
                row["same"] += previous.get(key) == value
                row["adjacent"] += last == (key, value)
                row["IQ"] += key[0] == "win" and key[1:] in iq
                previous[key] = value
                last = key, value

            if op < 0x80:
                write(("reg", op), word(p[1:]))
            elif op < 0x84:
                write(("win", op-0x80, p[1]), p[2])
            elif op == 0x88:
                write(("bbp", p[1]), p[2])
            elif op == 0x92:
                n = p[2]
                for j, v in enumerate(p[4+n:]):
                    write(("win", p[1], p[3+j%n]), v)
            else:
                last = None
                if op == 0x8e:
                    start = word(p[1:3])
                    visit(data[start:start+word(p[3:])], group)
                elif op == 0x91:
                    row["lut"] += 2*(1+p[4])
                elif op == 0x8c:
                    row["us"] += word(p[1:])
                elif op == 0x8b:
                    row["fields"] += 1
                elif 0x84 <= op <= 0x87:
                    row["read"] += 1

    visit(data)
    keys = "reg win bbp read fields lut us rewrite same adjacent IQ".split()
    print("group bytes", *keys)
    for g, row in stats.items():
        print(g, sizes[g], *(row[k] for k in keys))
    print("sum", sum(sizes.values()), *(sum(r[k] for r in stats.values()) for k in keys))


if __name__ == "__main__":
    profile(program(Path(sys.argv[1]) / "bsp/chip/ble_rf_tables_v15.h"))
