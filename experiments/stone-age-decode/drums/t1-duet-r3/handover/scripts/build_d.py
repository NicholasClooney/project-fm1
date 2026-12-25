# bars 7-8 above 1 kHz: v3.5 takes the highs of bars 5-12 from here (nothing but percussion sounds up there).
# Same hit-by-hit measurement as bars 21-28, on the original itself, 1-11.5 kHz, with left/right placement.
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, pickle, soundfile as sf
from dlib import *
import synth, build_b
from build_b2 import amp2pan
x=load(); m=x.mean(1); n=len(m)
bars=[7,8]; LO=900
a=int(pos(bars[0],0))-150; b=int(pos(bars[-1]+1,0))-150
sl=slice(a-8000,b+8000)
work=np.zeros(n); work[sl]=bp(m[sl],LO,11500); R=np.stack([bp(x[sl,c],LO,11500) for c in (0,1)],1)
def onsets_hf(sig,a,b,thr=0.10,mind=0.045):
    import scipy.signal as ss
    tot=np.zeros(b-a)
    for lo,hi in ((1000,1800),(1800,3600),(3600,7000),(7000,11000)):
        e=build_b.smooth_env(sig[a-4000:b+4000] if lo==0 else bp(sig[a-4000:b+4000],lo,hi))[4000:-4000]; e=np.convolve(e,np.ones(220)/220,'same'); l=np.log(e+3e-5); d=l[441:]-l[:-441]; d=np.concatenate([np.zeros(441),d]); tot+=np.maximum(d,0)
    pk,_=ss.find_peaks(tot,height=thr*tot.max(),distance=int(mind*SR)); out=[]
    for k in pk: out.append(a+int(k)-441+int(np.argmax(np.diff(tot[max(k-441,0):k+1]))) if k>441 else a+int(k))
    return sorted(set(out))
ons=onsets_hf(work,a,b); hits=[]
fb={}
for i,on in enumerate(ons):
    nxt=ons[i+1] if i+1<len(ons) else b
    La=min(nxt-on+int(0.010*SR),int(0.35*SR)); snip=work[on-PRE:on+La].copy(); f_=int(0.010*SR); snip[-f_:]*=0.5*(1+np.cos(np.pi*np.arange(f_)/f_)); snip[:PRE//2]*=np.linspace(0,1,PRE//2)
    v=synth.analyse(snip,nmodes=0,fmin=1000,fmax=3000,min_rel_db=-30,band=(LO,11500))   # noise bands only: no ringing partials carried across steps
    v['modes']=[]; v['length']=La+PRE; v['noise_len']=La
    t0=on-sl.start
    for nb in v['noise']:
        key=(nb['lo'],nb['hi'])
        if key not in fb: fb[key]=np.stack([bp(R[:,c],nb['lo'],nb['hi']) for c in (0,1)],1)
        F=fb[key][t0:t0+La]; nb['pan']=amp2pan(np.sqrt((F[:,0]**2).sum()),np.sqrt((F[:,1]**2).sum()))
    bb,s_,off=barstep(on-300); hits.append(dict(tau=float(on),bar=bb,step=s_,off=float(off),voice=v))
Y=np.zeros((n,2))
for i,h in enumerate(hits):
    v=h['voice']; w=synth.synth_stereo(v,n=v['length'],seed=501+i); s=int(h['tau']); e=min(s+len(w),n); Y[s:e]+=w[:e-s]
k=np.zeros(n); k[a+150:b-2000]=1
print(len(hits),'hits; per bar/step:',' '.join(f"b{h['bar']}s{h['step']}{h['off']/SR*1000:+.0f}" for h in hits))
for c,nm in ((0,'L'),(1,'R')): print(nm,'synth minus original above 900 Hz, dB per band',np.round(band_db(Y[:,c],k)[4:]-band_db(x[:,c],k)[4:],1))
hp=lambda s: bp(s[a:b],1000,11500)
print('mel distance above 1 kHz: %.2f dB (bars 5-6 vs 7-8 original: %.2f)'%(synth.distance(hp(m),hp(Y.mean(1))),synth.distance(bp(m[a-int(2*BARF):b-int(2*BARF)],1000,11500),hp(m))))
pickle.dump(dict(bars=bars,hits=hits,lo=LO),open('/home/user/work/d/D_new.pkl','wb')); sf.write('/home/user/work/d/D_syn_st.wav',Y,SR,subtype='FLOAT')
