# The noise part and the partials of a voice interfere, so the level of a synthesized hit moves by a dB or two with the noise sequence.
# Pick, per kit voice, the sequence (seed) whose hit sits closest to the reference hit it was measured from, band by band.
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, pickle
from dlib import *
import synth
from kit import REF
d=pickle.load(open('/home/user/work/d/kitA.pkl','rb')); SN=d['SN']
K=pickle.load(open('/home/user/work/d/A_stage2.pkl','rb'))['K']
EDG=[200,300,420,560,720,900,1120,1400,1750,2200,2750,3450,4300,5400,6800,8500,11000]
def be(y):
    S=np.abs(np.fft.rfft(y*np.hanning(len(y)),8192*4 if len(y)<8192*4 else None))**2; f=np.fft.rfftfreq(max(len(y),8192*4),1/SR)
    return np.array([S[(f>=a)&(f<b)].sum() for a,b in zip(EDG[:-1],EDG[1:])])
seeds={}
for name,v in K.items():
    lo,hi=REF[name][2:4]; hi=min(hi,1800) if name in ('ringa','ringb') else hi
    ref=SN[name][PRE:]; L=len(ref); er=be(ref); use=np.array([(a>=lo*0.95)&(b<=hi*1.05) for a,b in zip(EDG[:-1],EDG[1:])])&(er>1e-3*er.max()); w=np.sqrt(er[use]/er[use].sum())
    best=None; allc=[]
    for sd in range(1,25):
        y=synth.synth(v,n=L,seed=sd); f_=int(0.012*SR); y[-f_:]*=0.5*(1+np.cos(np.pi*np.arange(f_)/f_))
        dd=10*np.log10(be(y)[use]/er[use]); c=float((w*np.abs(dd)).sum()/w.sum()); allc.append(c)
        if best is None or c<best[0]: best=(c,sd,dd)
    seeds[name]=best[1]; print(f"{name:11s} seed {best[1]:2d}: weighted band error {best[0]:.2f} dB (median over seeds {np.median(allc):.2f}, worst {max(allc):.2f}); per band {np.round(best[2],1)}")
pickle.dump(seeds,open('/home/user/work/d/A_seeds.pkl','wb'))
