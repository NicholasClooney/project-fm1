# bars 5-20 against the recipe: find the kit sounds under the pitched parts and compare each with what pattern B (bars 23-24) has on that step
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, pickle, collections
from dlib import *
import scan
kn=pickle.load(open('/home/user/work/d/B_known.pkl','rb'))
pat=collections.defaultdict(dict)
for e in kn['ev']:
    if e['bar'] in (23,24) and e.get('note')!='ruff': pat[e['sound']][(e['bar']%2,e['step'])]=20*np.log10(max(e['gain'],1e-6))
for name in ('slap','tomd','conga','ringa','ringb','congaT'):
    thr=0.5; E=scan.scan(name,int(pos(5,0)),int(pos(21,0)),thr=thr)
    got=collections.defaultdict(dict)
    for e in E:
        k=(e['bar'],e['step']); 
        if k not in got[name] or e['ncc']>got[name][k][1]: got[name][k]=(20*np.log10(max(e['gain'],1e-6)),e['ncc'])
    exp=pat[name]; print(name,'| pattern B has it on (odd/even bar, step): ',' '.join(f"{'odd' if o else 'even'} s{s}:{g:+.1f}" for (o,s),g in sorted(exp.items(),key=lambda z:(-z[0][0],z[0][1]))))
    for sec,bars in (('5-12',range(5,13)),('13-20',range(13,21))):
        found=[];miss=[];extra=[]
        for b in bars:
            for (o,s),g in exp.items():
                if b%2==o:
                    if (b,s) in got[name]: found.append(got[name][(b,s)][0]-g)
                    else: miss.append(f"b{b}s{s}")
            for (bb,s),(g,nc) in got[name].items():
                if bb==b and (b%2,s) not in exp and nc>0.7: extra.append(f"b{bb}s{s}:{g:+.1f}/{nc:.2f}")
        print(f"   bars {sec}: found {len(found)} of {len(found)+len(miss)} expected hits; level against pattern B: median {np.median(found) if found else float('nan'):+.1f} dB (spread {np.percentile(found,10) if found else 0:+.1f}..{np.percentile(found,90) if found else 0:+.1f}); not found: {' '.join(miss[:12])}{' ...' if len(miss)>12 else ''}; strong unexpected: {' '.join(extra[:10])}")
