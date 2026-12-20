"""Rebuild the Both LTO link twice with one leaf substituted."""
import inspect
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

tools, rf = map(Path, sys.argv[1:])
work = Path(tempfile.mkdtemp(dir='scratch', prefix='m72.'))
m = runpy.run_path('ble-boot/m71-play/measure.py')
edit = m['edit']


def substitute(folder, tools, obj, connected):
    j = m['driver'](folder, tools, obj, connected)
    # Shadow only the angle-bracket stage include, keeping its original
    # source and constant table. Assert the target ABI at compile time.
    stage = folder/'ble-boot/m53-boot/staging'
    stage.mkdir(parents=True)
    original = Path('ble-boot/m53-boot/staging')
    (stage/'stage.c').write_text((original/'stage.c').read_text().replace('../protocol/', 'ble-boot/m53-boot/protocol/'))
    source = (original/'sha256.inc').read_text()
    first, tail = source.split('void sha256_transform(')
    _, rest = tail.split('void sha256_init(')
    (stage/'sha256.inc').write_text(edit(first, 'static const WORD k', 'const WORD k') + '''
_Static_assert(__builtin_offsetof(SHA256_CTX, state) == 76, "state");
_Static_assert(sizeof(WORD) == 4 && sizeof(k) == 256, "words");
void sha256_transform(SHA256_CTX *, const BYTE []);
void sha256_init(''' + rest)
    # Preserve M61 checks including exact map membership.
    code = inspect.getsource(j['link'])
    code = edit(code, 'options = []', f"options = ['-I', '{folder}', '-I', '.']")
    code = edit(code, 'expected.add(str(args.rf_object))',
                'expected.update([str(args.rf_object), str(objects[sources.index(Path("ble-boot/m72-asm/transform.S"))])])')
    exec(code, j)
    j['protocol'].append(Path('ble-boot/m72-asm/transform.S'))
    return j


def measure(label):
    raw, bss, stream, gap, d = m['link'](work, tools, rf/'both.o')
    packed, frames, digest = m['prefix'](tools, d, raw, bss, stream)
    phases = m['phases'](len(raw), bss, len(stream))
    assert bss == 1876
    symbols = subprocess.check_output([tools/'llvm-nm', '-S', '--size-sort', d/'study.elf'], text=True)
    text = [(int(n, 16), name) for _, n, kind, name in map(str.split, symbols.splitlines())
            if kind.lower() == 't']
    print(label, sorted(text, reverse=True)[:10])
    size, = [n for n, name in text if name == 'sha256_transform']
    result = size, len(raw), len(stream), gap, packed, packed-16112, phases[-1]
    print(label, 'leaf raw stream gap packed excess RX', result, 'prefix', packed-len(stream),
          'phases', phases, 'decoder frame sum', frames, digest, flush=True)
    if label == 'C':
        assert digest == '799a0d2a2f5bd979c9cef3f42042793257fda51ea0a651577b59b70a3e1f69cb'
        assert result == (324, 22208, 19297, 6977, 19833, 3721, 25592)
    else:
        from check import check
        assert result == (286, 22164, 19246, 7021, 19778, 3666, 25548)
        check(d, raw)
    return d, result


measure('C')
m['link'].__globals__['driver'] = substitute
folder, result = measure('ASM')
