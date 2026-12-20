"""Compare two GC roots, including separate decoder and payload costs."""
from binascii import crc_hqx
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, 'ble-boot/m53-boot/rf-study')
from pack import pack

d = Path(sys.argv[1])
body = bytearray(i % 251 for i in range(90104))
for name in ('fixture', 'changed'):
    data = body + b'APP1' + crc_hqx(body, 0).to_bytes(2, 'little') + b'\1\1'
    if name == 'fixture':
        assert sha256(data).hexdigest() == 'f666d446e99256740a2d0cc2177e708e45d5c29be797af2fbea3992c13d41aeb'
    (d / name).write_bytes(data)
    body[65552] ^= 1


def audit(name, root, sources):
    layout = (d / (name+'.map')).read_text()
    asm = (d / (name+'.asm')).read_text()
    raw = (d / (name+'.raw')).read_bytes()
    assert 'elf32-pi32v2' in asm and '<unknown>' not in asm
    assert set(re.findall(r'(\S+\.o):\(', layout)) == {str(d / (s+'.o')) for s in sources}
    sections = {key: (int(addr, 16), int(size, 16)) for addr, size, key in re.findall(
        r'^\s*(\w+)\s+\w+\s+(\w+)\s+\d+ (\.\w+)$', layout, re.M)}
    assert sections.get('.payload') == ((0x1c30000, 90112) if root == 'run' else None)
    base = sections['.text'][0]
    end, bss = sections.get('.bss', (base+len(raw), 0))
    assert 0 <= end-base-len(raw) < 8
    frames = {}
    for src in sources:
        for row in (d / (src + ".su")).read_text().splitlines():
            symbol, size, kind = row.split()
            assert kind == "static"
            frames[symbol.split(":")[-1]] = int(size)
    edges = {}
    for line in asm.splitlines():
        label = re.search(r"<(\w+)>:$", line)
        if label:
            current = label[1]
            edges[current] = set()
        if re.search(r"\b(call|goto)\b", line):
            dest = re.search(r"<(\w+)(?:\+[^>]+)?>", line)
            assert dest, line
            if dest[1] != current or "call" in line:
                edges[current].add(dest[1])

    seen = set()


    def bound(name, path=()):
        assert name not in path
        seen.add(name)
        # Count tail branches as calls too. The step switch stays within step.
        return frames[name] + max((bound(n, path + (name,)) for n in edges[name]), default=0)


    peak = bound(root)
    assert seen == edges.keys()
    if root != 'unpack':
        assert set('step advertise scan connect_link tick receive tx_done disconnect_link'.split()) <= seen
    if root == 'run':
        assert 'sha256_transform' in seen
    print(name, 'raw', len(raw), 'pad', end-base-len(raw), 'BSS', bss,
          'stack', peak, 'sha256', sha256(raw).hexdigest(), flush=True)
    return raw


decoder = audit('decoder', 'unpack', ['unpack'])
for name, root in [('base', 'step'), ('full', 'run')]:
    sources = ['probe', 'link', 'runtime'] + (['stage'] if root == 'run' else [])
    direct = audit(name+'2000', root, sources)
    if root == 'step':
        assert sha256(direct).hexdigest() == '6ae41507e34b5fec54881955bb210326da42ed11a32bb4c4dad5f8033c15a704'
    expanded = audit(name+'4000', root, sources)
    stream = pack(expanded)
    total = ((len(decoder)+3) & ~3) + len(stream)
    assert total <= 8192
    print(name, 'stream', len(stream), 'packed', total, flush=True)
    (d / name).write_bytes(stream)
    subprocess.run([d/'check', d/'fixture', d/'changed', d/name, d/(name+'4000.raw')],
                   check=True, timeout=45)
