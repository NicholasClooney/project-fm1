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
        b.write_text(text)
        app=w/'sizing'
        shutil.copytree(root/'src',app)
        (app/'fm1.toml').write_text(common+modes[name])
        result=subprocess.run([sys.executable,str(b),'sizing'],cwd=w,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        if result.returncode: raise RuntimeError(name+'\n'+result.stdout[-2000:])
        out=app/'build'
        assert not list(out.glob('*.fwsc'))
        data=(out/'probe.bin').read_bytes()
        stats=json.loads((out/'sizes.json').read_text())
        assert len(data)==stats['flash']
        stats['zlib9']=len(zlib.compress(data,9))
        stats['sram']=stats['pool']+stats['ramtext']+stats['ram']
        stats['text']=len((out/'text.bin').read_bytes())
        stats['sram_plus_text']=stats['sram']+stats['text']
        stats['features']=next(x.split('  (not built')[0].strip() for x in result.stdout.splitlines() if x.startswith('parts '))
        print(name,stats,flush=True)
        return stats
with ThreadPoolExecutor(max_workers=2) as ex:
    values=dict(zip(modes,ex.map(build,modes)))
report={'build_script_sha256':hashlib.sha256((src/'tools/build.py').read_bytes()).hexdigest(),'zlib':zlib.ZLIB_RUNTIME_VERSION,'measurements':values}
(root/'results.json').write_text(json.dumps(report,indent=2)+'\n')
