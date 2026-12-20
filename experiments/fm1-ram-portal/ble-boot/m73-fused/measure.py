"""Compare two PI32v2 links with the same calibrated Both object."""
from pathlib import Path
import runpy
import sys
import tempfile


def measure(tools, obj, entry):
    work = Path(tempfile.mkdtemp(dir='scratch', prefix=entry+'.compare.'))
    # Keep M71's reachability, decoder, DMA and host checks identical.
    script = work/'measure.py'
    source = Path('ble-boot/m71-play/measure.py').read_text()
    assert source.count('ble-boot/m71-play/full.c') == 2
    if entry == 'm73':
        source = source.replace('ble-boot/m71-play/full.c', 'ble-boot/m73-fused/full.c')
        # The wrapper includes M53's implementation and shares dispatch.
        old = "sources += j['protocol']"
        assert source.count(old) == 1
        source = source.replace(old, "sources += [Path('ble-boot/m73-fused/link.c') if p == "
                                "Path('ble-boot/m53-boot/protocol/link.c') else p for p in j['protocol']]")
    script.write_text(source)
    audit = runpy.run_path(str(script))
    raw, bss, stream, gap, folder = audit['link'](work, tools, obj)
    packed, frames, digest = audit['prefix'](tools, folder, raw, bss, stream)
    phases = audit['phases'](len(raw), bss, len(stream))
    result = len(raw), bss, len(stream), gap, packed
    if entry == 'm71':
        assert result == (22208, 1876, 19297, 6977, 19833)
        assert digest == '799a0d2a2f5bd979c9cef3f42042793257fda51ea0a651577b59b70a3e1f69cb'
    print(entry, folder, 'raw BSS stream gap packed', *result,
          'prefix', packed-len(stream), 'over', packed-16112,
          'static', phases, 'decoder frames', frames, 'peak stack unknown',
          digest, flush=True)
    return packed


if __name__ == '__main__':
    tools, obj = map(Path, sys.argv[1:])
    baseline = measure(tools, obj, 'm71')
    print('packed delta', measure(tools, obj, 'm73') - baseline)
