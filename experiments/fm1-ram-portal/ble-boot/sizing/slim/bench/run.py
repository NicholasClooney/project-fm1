#!/usr/bin/env python3
"""Read a local fm1-base snapshot, build in temporary copies. Never creates a firmware package."""
from pathlib import Path
import sys, os, shutil, tempfile, subprocess, hashlib, json, zlib
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent
os.chdir(root)
src=Path(sys.argv[1]).expanduser().resolve() if len(sys.argv)>1 and Path(sys.argv[1]).is_absolute() else None
if not src: sys.exit("Pass the absolute path to an fm1-base tree, including its bsp/ submodule.")
if not os.environ.get("JIELI_TOOLCHAIN"): sys.exit("Set JIELI_TOOLCHAIN to the root of the PI32v2 toolchain")
modes={
    'baseline':'',
    'ble':'ble = true\nble_stack = "own"\nble_diag = false\nble_remote = true\nble_pairing = true\n',
    'ap':'ble = true\nble_stack = "own"\nble_diag = false\nwifi = true\nwifi_stack = "own"\nwifi_ap = true\n',
    'both':'ble = true\nble_stack = "own"\nble_diag = false\nble_remote = true\nble_pairing = true\nwifi = true\nwifi_stack = "own"\nwifi_ap = true\n',
}
common='''name = "PROBE"
id_prefix = "FM-1_11"
usb_manufacturer = "Bench"
usb_product = "LAB"
usb_audio_in = false
usb_audio_out = false
words = "words.tsv"
ram_layout = "packed"
'''
modes={k:modes[v] for k,v in zip("ABCXDEL",("baseline","ble","ap","both","both","both","baseline"))}
modes["D"]=modes["B"]
modes["E"]=modes["B"].replace("ble_pairing = true","ble_pairing = false")
def build(name):
    with tempfile.TemporaryDirectory(dir=root) as td:
        w=Path(td)
        base=w/'base'
        shutil.copytree(src,base,ignore=shutil.ignore_patterns('.git','.toolchain','__pycache__'))
        b=base/'tools/build.py'
        text=b.read_text()
        # Only build the app, no SDK packaging files or update loader. Preserve reference checks.
        text=text[:text.index('    fm1pkg_make.SDK = a.sdk')] + '    OUT.mkdir(parents=True, exist_ok=True)\n    generate()\n' +text[text.index('    img, syms, dis, rt = build_app()'):]
        text=text.replace('    region = res_file(res_payload()) if CONF.get("resources") else None','    return  # measurement only, no firmware package\n    region = res_file(res_payload()) if CONF.get("resources") else None')
        text=text.replace('"-e", "_start", "-T", ld','"-e", "lab_entry", "-T", ld')
        idx=text.index('    if OPEN:',text.index('    LAYOUT = memory_regions(ld.read_text())'))
        text=text[:idx]+'    (OUT/"symbols").write_text(syms)\n    raise SystemExit(0)\n'+text[idx:]
        text=text.replace('"-ffunction-sections"','"-ffunction-sections", "-fdata-sections"')
        b.write_text(text)
        ld=base/'device/app_packed.ld'
        spec=ld.read_text().replace("0x02000120, LENGTH = 0x9DFBC","0x01C28000, LENGTH = 0x4C000").replace("0x01C00000, LENGTH = 0x74000","0x01C0A800, LENGTH = 0x1D800").replace('KEEP(*(.text.crt0))','KEEP(*(.lab_entry))').replace('KEEP(*(.ram_text*))','*(.ram_text*)').replace('_sram_end == _guard0','_sram_end == 0x01C28000')
        ld.write_text(spec)
        unity=base/'device/unity.c'
        unity.write_text('#define LAB '+str("ABCXDEL".index(name))+'\n'+unity.read_text()+'\n'+(root/'entry.c').read_text())
        app=w/'sizing'
        shutil.copytree(root/'src',app)
        (app/'fm1.toml').write_text(common+modes[name])
        result=subprocess.run([sys.executable,str(b),'sizing'],cwd=w,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        if result.returncode: raise RuntimeError(name+'\n'+result.stdout[-2000:])
        out=app/'build'
        shutil.copytree(out,root.parent/("obj"+name),dirs_exist_ok=True)
        assert not list(out.glob('*.fwsc'))
        import re
        syms=(out/'symbols').read_text()
        def at(k): return int(re.search(r'^([0-9a-f]+) .*\s'+k+r'$',syms,re.M)[1],16)
        assert at('lab_entry')==0x1c28000
        data=bytearray()
        for f,addr in [('text',0x1c28000),('ramtext',at('_rt_load')),('data',at('_data_load'))]:
            path=out/(f+'.bin')
            if not path.exists(): continue
            offset=addr-0x1c28000
            assert offset>=len(data)
            data.extend(bytes(offset-len(data))+path.read_bytes())
        assert len(data)<=0x4c000
        obj=zlib.compress(data,9)
        assert zlib.decompress(obj)==data
        stats=dict(raw=len(data),zlib9=len(obj),low_sram=at('_pool_end')-0x1c0a800,entry=hex(at('lab_entry')))
        import lzma, struct
        enc=lzma.compress(data,format=lzma.FORMAT_RAW,filters=[dict(id=lzma.FILTER_LZMA1,preset=9|lzma.PRESET_EXTREME,dict_size=1<<20,lc=1,lp=1,pb=1)])
        subprocess.run(['cc','-O2','-I',str(base/'device'),str(root/'decode.c'),'-o',str(w/'decode')],check=True)
        mem=subprocess.check_output([str(w/'decode')],input=struct.pack('<II',len(data),len(enc))+data+enc)
        stats.update(lzma=len(enc),decoder_scratch=int(mem),sha256=hashlib.sha256(data).hexdigest())
        print(name,stats,flush=True)
        (root/'results'/(name+'.json')).write_text(json.dumps(stats))
        return stats
if len(sys.argv)>2: modes={k:modes[k] for k in sys.argv[2]}
with ThreadPoolExecutor(max_workers=2) as ex:
    values=dict(zip(modes,ex.map(build,modes)))
report={'build_script_sha256':hashlib.sha256((src/'tools/build.py').read_bytes()).hexdigest(),'zlib':zlib.ZLIB_RUNTIME_VERSION,'measurements':values}
(root/'results.json').write_text(json.dumps(report,indent=2)+'\n')
