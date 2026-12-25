# kit sounds under the pitched parts (bars 5-20): per section, bar parity and step, how many of the 4 bars have the hit, at what level
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, pickle, collections
from dlib import *
import scan
kn=pickle.load(open('/home/user/work/d/B_known.pkl','rb'))
patB=collections.defaultdict(dict)
for e in kn['ev']:
    if e['bar'] in (23,24) and e.get('note')!='ruff': patB[e['sound']][(e['bar']%2,e['step'])]=(20*np.log10(max(e['gain'],1e-6)),e['tau']-pos(e['bar'],e['step']))
out={}
for name in ('slap','tomd','conga','ringa','ringb','congaT'):
    E=scan.scan(name,int(pos(5,0))-2000,int(pos(21,0)),thr=0.55)
    best={}
    for e in E:
        k=(e['bar'],e['step'])
        if e['gain']>10**(-14/20) and (k not in best or e['ncc']>best[k]['ncc']): best[k]=e
    for sec,b0 in (('5-12',5),('13-20',13)):
        for par in (1,0):
            bars=[b for b in range(b0,b0+8) if b%2==par]
            for st in range(16):
                got=[best[(b,st)] for b in bars if (b,st) in best]
                inB=(par,st) in patB[name]
                if len(got)>=3 or inB:
                    g=[20*np.log10(e['gain']) for e in got]; nc=[e['ncc'] for e in got]; off=[e['tau']-pos(e['bar'],e['step']) for e in got]
                    ok=len(got)>=3 and np.median(nc)>=0.72 and (max(g)-min(g)<6 if len(g)>1 else True)
                    out[(name,sec,par,st)]=dict(n=len(got),g=float(np.median(g)) if g else None,ncc=float(np.median(nc)) if nc else None,off=float(np.median(off)) if off else None,B=patB[name].get((par,st)),ok=bool(ok),spread=float(max(g)-min(g)) if g else None)
                    r=out[(name,sec,par,st)]
                    print(f"{name:7s} bars {sec:5s} {'odd ' if par else 'even'} s{st:<2d}: found {r['n']}/4"+(f", level {r['g']:+.1f} dB (spread {r['spread']:.1f}), match {r['ncc']:.2f}" if g else '')+(f" | pattern B {r['B'][0]:+.1f}" if inB else ' | not in pattern B')+('' if ok else '  [not reliable]'))
pickle.dump(out,open('/home/user/work/d/mid_detect.pkl','wb'))
