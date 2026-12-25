# pattern A (bars 1-4): events of the mid drums and notes of the low drum
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, scipy.signal as ss, pickle, json
from dlib import *
import synth, kit, scan as scn, lf
from kit import REF, m, n
d=pickle.load(open('/home/user/work/d/kitA.pkl','rb')); K=d['K']; SN=d['SN']; REFON=d['REFON']
A0=0; A1=int(pos(5,0))
def dominant(E,win=0.09):
    keep=[]
    for e in sorted(E,key=lambda e:-e['gain']):
        if all(abs(e['tau']-k['tau'])>win*SR for k in keep): keep.append(e)
    return sorted(keep,key=lambda e:e['tau'])
ev=[]
for name,thr,mindb,win in (('slap',0.9,-12,0.09),('tomd',0.9,-12,0.09),('conga',0.9,-24,0.09),('ringa',0.9,-12,0.09),('ringb',0.8,-14,0.09),('congaT',0.9,-12,0.05)):
    E=[e for e in scn.scan(name,A0,A1,thr=thr) if 20*np.log10(max(e['gain'],1e-9))>mindb]; ev+=dominant(E,win)
ev=[e for e in ev if not (e['sound']=='conga' and any(k['sound']=='ringa' and abs(k['tau']-e['tau'])<0.07*SR for k in ev))]
# the faint tuned-drum hit on step 2 of odd bars
offt=REFON['tomd']-pos(*REF['tomd'][:2]); yy=bp(m,520,1000); L_=PRE+int(0.05*SR); w=yy[REFON['tomd']-PRE:REFON['tomd']-PRE+L_]
for bar in (1,3):
    p=int(pos(bar,2)+offt); seg=yy[p-PRE-400:p-PRE+400+L_]; c=ss.correlate(seg,w,'valid'); e2=np.sqrt(ss.correlate(seg**2,np.ones(L_),'valid')*(w**2).sum()); nc=c/e2; k=int(np.argmax(nc))
    if nc[k]>0.6: ev.append(dict(sound='tomd',bar=bar,step=2,off=float(k-400),tau=float(p-400+k),gain=float(c[k]/(w**2).sum()),ncc=float(nc[k]),note='ghost'))
ev=[e for e in ev if e['gain']>0.05]
# the ruff before the loud ringing-drum hit of even bars: two softer strokes 74 and 37 ms earlier (levels read from the 480-1100 Hz envelope: -25 and -12 dB under the loud one)
for L in [e for e in ev if e['sound']=='ringa' and e['gain']>1.4]:
    for dt,db in ((-0.074,-25.0),(-0.037,-12.0)):
        ev.append(dict(sound='ringa',bar=L['bar'],step=9,off=0.0,tau=L['tau']+dt*SR,gain=L['gain']*10**(db/20),ncc=0.0,note='ruff'))
ev=sorted(ev,key=lambda e:e['tau'])
for nme in ('slap','tomd','conga','congaT','ringa','ringb'):
    print(nme,'|',' '.join(f"b{e['bar']}s{e['step']}{e['off']/SR*1000:+.0f}ms:{20*np.log10(max(e['gain'],1e-9)):+.1f}/{e['ncc']:.2f}" for e in ev if e['sound']==nme))
# ---------- low drum notes: steps 0 (slow glide), 3, 7, 9, 11 (plain), 4, 12 (fast swoop); each note is cut by the next
y_lf=bp(m,lf.LO,lf.HI); tc,ftr,atr=lf.track(y_lf[:A1+8000])
on=[p for p,s in lf.onsets_lf(y_lf,0,A1+3000) if s>0.07 and barstep(p)[1] in (0,3,4,7,9,11,12) and abs(barstep(p)[2])<0.03*SR]
on=[60]+[p for p in on if p>2000]
notes=[]; lf_syn=np.zeros(n)
KN=np.array([0,2,4,6,8,10,13,16,20,25,32,40,50,64,80,100,125,160,200,250,320,400,500,640])/1000.0
for i,p in enumerate(on):
    if p>=A1: break
    nxt=on[i+1] if i+1<len(on) else p+int(0.6*SR)
    p0=max(p-int(0.008*SR),PRE); seg=y_lf[p0-PRE:nxt-int(0.004*SR)].copy(); nn=len(seg)
    fg=np.interp(np.arange(p0-PRE,p0-PRE+nn),tc,ftr); k25=PRE+int(0.03*SR); fg[:k25]=fg[min(k25,nn-1)]
    kn=KN[KN<(nn-PRE)/SR-0.001]
    md,y1=lf.analyse_note(seg,fg,kn=kn); parts=[md]; b,s,o=barstep(p0)
    if s in (0,3):      # the steady 245 Hz tone that sounds from step 0 until the swoop on step 4
        more,_=synth.analyse_modes(seg-y1,nmodes=1,fmin=225,fmax=262,min_rel_db=-40); parts+=more
    typ='glide' if s==0 else ('swoop' if s in (4,12) else 'plain')
    notes.append(dict(tau=float(p0),bar=b,step=s,type=typ,dur=float((nxt-p0)/SR),partials=parts))
    yy_=np.zeros(nn-PRE)
    for q in parts: yy_+=synth.synth_mode(q,nn-PRE)
    c_=float(np.clip(10*np.log10((seg[PRE:]**2).sum()/((yy_**2).sum()+1e-20)),-3,3))
    for q in parts: q['a_db']=[v_+c_ for v_ in q['a_db']]
    yy_*=10**(c_/20)
    f_=int(0.004*SR); yy_[-f_:]*=0.5*(1+np.cos(np.pi*np.arange(f_)/f_)); lf_syn[p0:p0+len(yy_)]+=yy_
mk=np.zeros(n); mk[2000:A1]=1
print('low drum: %d notes; low band residual %.1f dB of original'%(len(notes),10*np.log10((((y_lf-lf_syn)*mk)**2).sum()/((y_lf*mk)**2).sum())))
print('  notes:',' '.join(f"b{q['bar']}s{q['step']}:{q['partials'][0]['f'][0]:.0f}>{q['partials'][0]['f'][-1]:.0f}Hz/{max(q['partials'][0]['a_db']):.0f}dB+{len(q['partials'])-1}" for q in notes[:14]))
pickle.dump(dict(ev=ev,notes=notes,lf_syn=lf_syn),open('/home/user/work/d/A_stage1.pkl','wb'))
