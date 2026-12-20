"""Compile pinned data into scratch only. Compare native mocks, never run PI32."""
from pathlib import Path
from hashlib import sha256
from subprocess import check_call, check_output
import sys
import tempfile

sys.path[:0] = ['ble-boot/m53-boot/rf-study', 'ble-boot/sizing/radio']
from rf_trace import encode, program, records
from test_rf import harness
from measure import pack

src = Path('ble-boot/m59-rf')
old = Path('ble-boot/m53-boot/rf-study')
chip = Path(sys.argv[1])/'bsp/chip'
tools = Path(sys.argv[2])
Path('scratch').mkdir(exist_ok=True)
d = Path(tempfile.mkdtemp(prefix='m59.', dir='scratch'))
print(d, flush=True)
for file, digest in [
    ('fm1_ble','468b997b0141e71e38382feea995b61e61abe36f25f5750e26728438a9352d9f'),
    ('fm1_ble_rf','73e58bfef7390ace6fcd0f9ab26d02b235a1a4e14510a1f7328283586a774a95'),
    ('fm1_rf_cal','06a2507034ffa993b94e6b8b0174160ba4f9d85ba1b794f5cc4f9bbd8fb2abdc'),
    ('ble_rf_tables_v15','3a092990c35760c8535f3bc209b21b8b51422547737882ce2b75422c34184bf8')]:
    if sha256((chip/(file+'.h')).read_bytes()).hexdigest() != digest:
        raise ValueError(file)
table = chip/'ble_rf_tables_v15.h'
data = program(table)
assert [p[1:5] for _, p in records(data) if p[0]==145] == [bytes([14,13,0,255])]
compact = encode(data, {'ramp','span'})
assert len(compact)==4491
cal = (chip/'fm1_rf_cal.h').read_text()
vga = cal.split('fm1_rfc_vga[42][4] = ')[1].split(';')[0]
(d/'tables.h').write_text('/* Scratch derivative: M47 ramp/span, VGA data only */\n'
    + cal.split('*/')[0]+'*/\nstatic const B vga[42][4] = '+vga+';\n'
    + '#ifdef REFERENCE\n#define program ble_rf_prog\n#else\nstatic const B program[] = {'+','.join(map(str,compact))+ '};\n#endif\n'+table.read_text())

def host(name, source, *args):
    check_call(['clang','-O2','-Wall','-Werror','-Wno-unused-function','-Wno-unused-value','-Wno-unused-variable',
                '-fsanitize=undefined,bounds','-fno-sanitize-recover=all','-I',d,'-I',old,
                '-I',chip,source,'-o',d/name,*args])
    return d/name

(d/'oracle.c').write_text(harness(chip))
oracle = host('oracle',d/'oracle.c')
mock = host('mock',src/'test.c','-DMOCK')
for seed in ('0','1','173'):
    trace = check_output([oracle,seed,'1']).decode().splitlines()
    tags = 'section reg burst win readwin bbp spi delay scan trim'.split()
    expected = []
    for line in trace:
        _,tag,a,b,c = line.split()
        if tag in tags:
            expected.append((tag,a,b,'0' if tag=='readwin' else c))
    actual = [tuple(line.split()) for line in check_output([mock,seed]).decode().splitlines()]
    for i,(x,y) in enumerate(zip(expected, actual)):
        assert x==y,(seed,i,x,y)
    assert len(expected)==len(actual)
    print('matched',seed,len(actual))
def messages(name,*flags):
    result = check_output([host(name,src/'test.c',*flags)])
    print(name,len(result)//16,sha256(result).hexdigest())
    return result

compact_trace = messages('unit')
assert compact_trace == messages('full','-DREFERENCE')
(d/'check.c').write_text((old/'check.c').read_text().replace('[4096]','[32768]'))
check = host('check', d/'check.c')

def build(name, entry, base, *flags):
    obj,elf,raw = (d/(name+ext) for ext in ('.o','.elf','.raw'))
    source = old/'unpack.c' if entry=='unpack' else src/'radio.c'
    sections_flags = [] if entry=='unpack' else ['-ffunction-sections','-fdata-sections']
    check_call([tools/'clang','-target','pi32v2','-mcpu=r3','-Oz','-fno-jump-tables',
                '-ffreestanding','-fno-builtin','-Wall','-Werror','-fstack-usage',
                *sections_flags,'-I',d,*flags,'-c',source,'-o',obj])
    check_call([tools/'ld.lld','--gc-sections','-T',old/'measure.ld',
                '--defsym=base='+hex(base),'-e',entry,'-Map='+str(d/name)+'.map',obj,'-o',elf])
    check_call([tools/'llvm-objcopy','-O','binary',elf,raw])
    sections = check_output([tools/'llvm-readelf','-SW',elf]).decode()
    asm = check_output([tools/'llvm-objdump','-d',elf])
    (d/(name+'.asm')).write_bytes(asm)
    assert b'<unknown>' not in asm
    assert '.data ' not in sections
    if entry!='unpack':
        link = (d/(name+'.map')).read_text()
        for symbol in ['ble_rf_fields','ble_rf_addr','ble_rf_agc','vga',
                       'ble_rf_prog' if '-DREFERENCE' in flags else 'program']:
            assert '.rodata.'+symbol+')' in link
    print(name,len(raw.read_bytes()),*[s.strip() for s in sections.splitlines()
                                      if any(k in s for k in ('.text ','.rodata ','.bss '))])
    return raw

decoder = build('decoder','unpack',0x1c02000)
for name,flags in [('rf',[]),('union',['-DCOMBINED']),('reference',['-DREFERENCE'])]:
    build(name,'entry',0x1c02000,*flags)
    raw = build(name+'-out','entry',0x1c05000,*flags)
    stream = d/(name+'.lz')
    stream.write_bytes(pack(raw.read_bytes()))
    check_call([check,stream,raw])
    size = len(stream.read_bytes()) + ((len(decoder.read_bytes())+3)&~3)
    print(name,'packed',size,'gap',12288-size)
    assert size<=12288
