"""Prepare a separate experimental fm1-base tree. No USB or device operations."""
import argparse, re, shutil, subprocess, sys, tomllib, hashlib, json, difflib
from pathlib import Path
S=4096
def require(ok,reason):
    if not ok: raise ValueError(reason)
def intersect(a,b,c,d): return a<d and b>c
def layout(app,lo,hi,protected=()):
    require(0x97000<=lo<hi<=0xe0000 and not (lo%S or hi%S),'reservation outside aligned store area')
    cfg=tomllib.loads((app/'fm1.toml').read_text())
    end=cfg.get('app_end',0x93000)
    require(0x93000<=end<=lo and end%S==0,'application slot crosses reservation or invalid end')
    require(not any(k.startswith(('app_clear','app_steps','res_','xres','resources','store_pool')) for k in cfg),'custom erase/resource layout')
    h=(app/'app.h').read_text()
    matches=list(re.finditer(r'(?m)^\s*#define[ \t]+APP_STORE_MAP[ \t]+\{([^{}]+)\}',h))
    require(len(matches)==1,'expected one literal APP_STORE_MAP')
    m=matches[0]
    body=m[1].replace('\\\n','').strip().rstrip(',')
    parts=[x.strip() for x in body.split(',')]
    require(all(re.fullmatch(r'0[xX][0-9a-fA-F]+[uU]?',x) for x in parts),'unsupported computed map')
    for f in app.rglob('*'):
        if 'build' in f.relative_to(app).parts or f.suffix not in ('.c','.h','.inc','.cpp','.cc','.S'): continue
        require(not re.search(r'APP_STORE_(?:POOL|SPARE|HOME)|APP_RES_BASE|plat_(?:data|flash|pool)_|\b(?:sfc_|flash_)(?:prog|write|erase)|\bfl_(?:erase|prog)',f.read_text(errors='replace')),f'raw storage or pool requires review: {f.name}')
    old=[int(x.rstrip("Uu"),16) for x in parts]
    floor=max(end,0x97000)
    for i,a in enumerate(old):
        require(a%S==0 and (floor<=a<=0xde000 or a in (0xfc000,0xfd000,0xe5000)) and all(abs(a-b)>=2*S for b in old[:i]),'invalid store pair or overlap')
    require(not any(intersect(a,a+2*S,lo,hi) for a in protected),'reservation overlaps protected storage')
    new=old.copy()
    for i,a in enumerate(old):
        if not intersect(a,a+2*S,lo,hi): continue
        # Prefer the gap immediately past the reservation. Do not recycle any old pair.
        candidates=[b for b in range(0xde000,floor-1,-S) if not intersect(b,b+2*S,lo,hi) and all(abs(b-c)>=2*S for c in old+new+list(protected))]
        require(candidates,'no free 8 KiB pair in declared layout')
        new[i]=min(candidates,key=lambda b:abs(b-a))
    idx=iter(new)
    newbody=re.sub(r'0[xX][0-9a-fA-F]+[uU]?',lambda x: f'0x{next(idx):X}u',m[1])
    updated=h[:m.start(1)]+newbody+h[m.end(1):] if old!=new else h
    return old,new,h,updated,end
def compiled(p):
    s=p.read_text()
    def read(key):
        m=re.search('^@fm1b_probe_'+key+' = .*$',s,re.M)
        require(m and 'zeroinitializer' not in m[0],'unknown compiler probe')
        return list(map(int,re.findall(r'\bi32 (-?\d+)',m[0])))
    area=read('area')
    require(len(area)==8 and area[2]==0,'unexpected compiler storage model')
    return read('map')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('project',type=Path)
    p.add_argument('--app',default='app')
    p.add_argument('--start',type=lambda v:int(v,0),default=0xb9000)
    p.add_argument('--end',type=lambda v:int(v,0),default=0xdc000)
    p.add_argument('--out',type=Path,help='new project directory, outside original')
    p.add_argument('--build',action='store_true',help='run trusted fm1-base build in copy and verify LLVM probe')
    p.add_argument('--preserve-sleep3',action='store_true',help='exclude Sleep 3 store pairs for newly relocated objects only')
    o=p.parse_args()
    require(re.fullmatch('[A-Za-z0-9_-]+',o.app),'invalid app folder')
    root=o.project.resolve()
    protected=[]
    if o.preserve_sleep3:
        data=json.loads((Path(__file__).resolve().parents[1]/'analyzer/profiles.json').read_text())
        protected=[int(a,0) for r in data if r['name']=='Tidepool Sleep 3' for a,b,label in r['claims'] if label=='A/B pair']
        require(len(protected)==20,'missing Sleep 3 profile')
        print('Only new destinations are protected. Existing shared settings/panel addresses still require review.')
    old,new,h,updated,end=layout(root/o.app,o.start,o.end,protected)
    diff=''.join(difflib.unified_diff(h.splitlines(True),updated.splitlines(True),'a/'+o.app+'/app.h','b/'+o.app+'/app.h'))
    print(diff or 'No declared collision. Runtime and upgrade paths remain unverified.')
    if not o.out:
        require(not o.build,'--build needs --out')
        return 2 if diff else 0
    out=o.out.resolve()
    require(not out.exists() and not out.is_relative_to(root),'use new output outside source')
    shutil.copytree(root,out,ignore=shutil.ignore_patterns('.git','build','.venv','__pycache__'),symlinks=True)
    dest=out/o.app
    require(not dest.is_symlink() and not (dest/'app.h').is_symlink(),'refusing symlinked output')
    require(not (out/'reservation.patch').is_symlink() and not (out/'layout.json').is_symlink(),'symlinked output metadata')
    (dest/'app.h').write_text(updated)
    (out/'reservation.patch').write_text(diff)
    if not o.build: return 0
    subprocess.run([sys.executable,'base/tools/build.py',o.app],cwd=out,check=True)
    build=dest/'build'
    require(compiled(build/'store_probe.ll')==new,'compiled map differs')
    packages=list(build.glob('*.fwsc'))
    require(len(packages)==1,'expected exactly one package')
    package=packages[0]
    report={'sha256':hashlib.sha256(package.read_bytes()).hexdigest(),'package':package.name,'app_end':end,'reservation':[o.start,o.end],'old_map':old,'map':new,'status':'REVIEW','migration_required':old!=new}
    (out/'layout.json').write_text(json.dumps(report,indent=2)+'\n')
    print('REVIEW: compiled layout only. No save migration or hardware verification.')
    return 0
if __name__=='__main__':
    try: sys.exit(main())
    except (ValueError,OSError,subprocess.CalledProcessError) as err:
        sys.exit('BLOCK: '+str(err))
