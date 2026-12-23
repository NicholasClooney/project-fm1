import sys, numpy as np, soundfile as sf
BAR=105808; sr=44100; N=8192; PAD=32768; f=np.fft.rfftfreq(PAD,1/sr)
def P(o,b,t0,t1):
    a=(b-1)*BAR+int(t0*sr); e=(b-1)*BAR+int(t1*sr); acc=0; c=0
    for s in range(a,e-N,N//4): acc=acc+np.abs(np.fft.rfft(o[s:s+N]*np.hanning(N),PAD))**2; c+=1
    return acc/c
def resid(o,tb,db,t0,t1): return np.maximum(sum(P(o,b,t0,t1) for b in tb)/len(tb)-sum(P(o,b,t0,t1) for b in db)/len(db),0)
edges=[400,520,660,1000,1500,2200,3000,3300,3600,4200,6000,9000]
O=sf.read('/home/user/sa/audio/sabgm_t1.wav')[0].mean(1)
SP=(("D5 roll 9/11",(9,11),(5,7),1.86,2.38),("D5 roll 10/12",(10,12),(6,8),0.02,0.84),("G5 roll 12",(12,),(8,),1.2,2.38),("triplets 9/11",(9,11),(5,7),0.0,1.8))
RO=[resid(O,tb,db,t0,t1) for _,tb,db,t0,t1 in SP]
print("band levels mine-orig dB  ("+" ".join(str(e) for e in edges)+")")
for p in sys.argv[1:]:
    x=sf.read(p)[0].mean(1)
    for (nm,tb,db,t0,t1),Ro in zip(SP,RO):
        R=resid(x,tb,db,t0,t1); print(f" {p.split('/')[-1]:14s} {nm:14s} "+" ".join(f"{10*np.log10((R[(f>=lo)&(f<hi)].sum()+1e-9)/(Ro[(f>=lo)&(f<hi)].sum()+1e-9)):+4.0f}" for lo,hi in zip(edges[:-1],edges[1:])))
