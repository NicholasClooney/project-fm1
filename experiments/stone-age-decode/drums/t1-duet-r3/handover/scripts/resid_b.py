# bars 21-28: take the known bars 1-4 sounds out (their own reference hits from the recording, scaled and aligned), leaving the sounds that are new there.
# The result is game audio used for measuring only; it stays in the scratch folder.
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, scipy.signal as ss, pickle, soundfile as sf
from dlib import *
import kit, scan as scn, lf
from kit import REF, m, n, x
d=pickle.load(open('/home/user/work/d/kitA.pkl','rb')); REFON=d['REFON']
sA=pickle.load(open('/home/user/work/d/A_stage1.pkl','rb')); notesA=sA['notes']
B0=int(pos(21,0))-3000; B1=min(int(pos(29,0)),n)
def dominant(E,win):
    keep=[]
    for e in sorted(E,key=lambda e:-e['gain']):
        if all(abs(e['tau']-k['tau'])>win*SR for k in keep): keep.append(e)
    return sorted(keep,key=lambda e:e['tau'])
def frac_place(y,w,tau,g):
    i,f=split(tau-PRE); seg=np.convolve(w,FR[f]); a=i-HT; lo=max(a,0); hi=min(a+len(seg),len(y))
    if hi>lo: y[lo:hi]+=g*seg[lo-a:hi-a]
res=m.copy(); resS=x.copy(); ev=[]
for name,thr,mindb,win in (('slap',0.85,-12,0.09),('tomd',0.8,-12,0.09),('conga',0.9,-12,0.09),('ringa',0.9,-12,0.09),('ringb',0.8,-8,0.09),('congaT',0.8,-12,0.05)):
    E=[e for e in scn.scan(name,B0,B1,thr=thr) if 20*np.log10(max(e['gain'],1e-9))>mindb]; E=dominant(E,win)
    if name=='conga': E=[e for e in E if e['step'] in (6,12)]
    lo,hi=REF[name][2:4]; hi=min(hi,3000) if name not in ('slap',) else hi
    yb=bp(m,lo,hi); L=int(REF[name][4]*SR)+PRE; w=yb[REFON[name]-PRE:REFON[name]-PRE+L].copy(); f_=400; w[-f_:]*=0.5*(1+np.cos(np.pi*np.arange(f_)/f_))
    for e in E: frac_place(res,w,e['tau'],-e['gain'])
    for c in (0,1):
        wc=bp(x[REFON[name]-PRE-3000:REFON[name]-PRE+L+3000,c],lo,hi)[3000:3000+L].copy(); wc[-f_:]*=0.5*(1+np.cos(np.pi*np.arange(f_)/f_)); col=resS[:,c].copy()
        for e in E: frac_place(col,wc,e['tau'],-e['gain'])
        resS[:,c]=col
    ev+=E
    print(name,'|',' '.join(f"b{e['bar']}s{e['step']}{e['off']/SR*1000:+.0f}ms:{20*np.log10(max(e['gain'],1e-9)):+.1f}/{e['ncc']:.2f}" for e in E))
# ruff strokes before the loud ringing-drum hit of even bars
lo,hi=REF['ringa'][2],3000; yb=bp(m,lo,hi); L=int(REF['ringa'][4]*SR)+PRE; wr=yb[REFON['ringa']-PRE:REFON['ringa']-PRE+L].copy(); wr[-400:]*=0.5*(1+np.cos(np.pi*np.arange(400)/400))
for Lh in [e for e in ev if e['sound']=='ringa' and e['bar']%2==0]:
    for dt,db in ((-0.074,-25.0),(-0.037,-12.0)):
        e=dict(sound='ringa',bar=Lh['bar'],step=9,off=0.0,tau=Lh['tau']+dt*SR,gain=Lh['gain']*10**(db/20),ncc=0.0,note='ruff'); frac_place(res,wr,e['tau'],-e['gain']); ev.append(e)
        for c in (0,1):
            wc=bp(x[REFON['ringa']-PRE-3000:REFON['ringa']-PRE+L+3000,c],lo,hi)[3000:3000+L].copy(); wc[-400:]*=0.5*(1+np.cos(np.pi*np.arange(400)/400)); col=resS[:,c].copy(); frac_place(col,wc,e['tau'],-e['gain']); resS[:,c]=col
# low drum: each note of bars 21-28 against the same note of bars 1-2 (35-270 Hz), plus its strike noise (300-3000 Hz, 100 ms)
ylf=bp(m,35,270); ymid=bp(m,300,3000); ycore=bp(m,85,215); ylfS=bp(x,35,270); ymidS=bp(x,300,3000)
refn={(q['bar'],q['step']):q for q in notesA if q['bar'] in (1,2)}
refn[(1,0)]=dict(refn[(2,0)]) if (2,0) in refn else refn.get((1,0))   # bar 1's first hit is cut by the file start: use bar 3's
for q in notesA:
    if q['bar']==3 and q['step']==0: refn[(1,0)]=q
lownotes=[]
for bar in range(21,29):
    for st in (0,3,4,7,9,11,12):
        q=refn.get((1 if bar%2 else 2,st)); 
        if q is None: continue
        a0=int(q['tau']); L=int(q['dur']*SR)-int(0.004*SR); p=int(round(pos(bar,st)+(q['tau']-pos(q['bar'],q['step']))))
        w=ycore[a0:a0+min(L,int(0.12*SR))]; seg=ycore[p-120:p+120+len(w)]
        if len(seg)<len(w)+240: continue
        c=ss.correlate(seg,w,'valid'); k=int(np.argmax(c)); d_=0.5*(c[k-1]-c[k+1])/(c[k-1]-2*c[k]+c[k+1]+1e-20) if 0<k<len(c)-1 else 0
        g=float(np.clip(c[k]/(w**2).sum(),0.5,1.6)); tau=p-120+k+d_
        if st in (0,4,12): g=1.0     # other low sounds overlap these hits here; the drum itself plays as in bars 1-2
        nc=c[k]/np.sqrt((w**2).sum()*(seg[k:k+len(w)]**2).sum()+1e-20)
        wl=ylf[a0-PRE:a0+L].copy(); wl[:PRE//2]*=np.linspace(0,1,PRE//2); wl[-176:]*=0.5*(1+np.cos(np.pi*np.arange(176)/176)); frac_place(res,wl,tau,-g)
        wm=ymid[a0-PRE:a0+int(0.1*SR)].copy(); wm[:PRE//2]*=np.linspace(0,1,PRE//2); wm[-400:]*=0.5*(1+np.cos(np.pi*np.arange(400)/400)); frac_place(res,wm,tau,-g)
        for c in (0,1):
            col=resS[:,c].copy(); wl=ylfS[a0-PRE:a0+L,c].copy(); wl[:PRE//2]*=np.linspace(0,1,PRE//2); wl[-176:]*=0.5*(1+np.cos(np.pi*np.arange(176)/176)); frac_place(col,wl,tau,-g)
            wm=ymidS[a0-PRE:a0+int(0.1*SR),c].copy(); wm[:PRE//2]*=np.linspace(0,1,PRE//2); wm[-400:]*=0.5*(1+np.cos(np.pi*np.arange(400)/400)); frac_place(col,wm,tau,-g); resS[:,c]=col
        lownotes.append(dict(bar=bar,step=st,tau=float(tau),gain=g,ncc=float(nc),type=q['type'],ref=(q['bar'],q['step'])))
print('low drum notes vs bars 1-2: gain dB / match:',' '.join(f"b{q['bar']}s{q['step']}:{20*np.log10(q['gain']):+.1f}/{q['ncc']:.2f}" for q in lownotes[:14]))
mk=np.zeros(n); mk[B0+3000:B1-3000]=1
print('bands',[f'{lo}-{hi}' for lo,hi in BANDS]); print('what is left of bars 21-28 after taking the known sounds out, dB:',np.round(band_db(res,mk)-band_db(m,mk),1))
sf.write('/home/user/work/d/GAME_AUDIO_resid_b.wav',res,SR,subtype='FLOAT'); sf.write('/home/user/work/d/GAME_AUDIO_resid_b_st.wav',resS,SR,subtype='FLOAT')
print('stereo remainder mean vs mono remainder, dB:',round(10*np.log10(((resS.mean(1)-res)[B0:B1]**2).mean()/(res[B0:B1]**2).mean()+1e-12),1))
pickle.dump(dict(ev=ev,lownotes=lownotes),open('/home/user/work/d/B_known.pkl','wb'))
