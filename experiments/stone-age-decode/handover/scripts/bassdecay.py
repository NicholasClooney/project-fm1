# how the original's bass notes fade and start: per-overtone levels over time, and a fit of the onset slide (depth, time constant, start time)
import numpy as np, soundfile as sf, scipy.signal as ss, itertools
BAR=105808; SR=44100; BEAT=BAR/4
o,_=sf.read('/home/user/sa/audio/sabgm_t1.wav'); o=o.mean(1)
def kern(sig):
    k=np.arange(-int(4*sig*SR),int(4*sig*SR)+1); g=np.exp(-0.5*(k/(sig*SR))**2); return g/g.sum()
def demod(x,f,s,n,g):
    L=len(g); seg=x[s-L:s+n+L]; t=np.arange(len(seg))/SR
    return ss.fftconvolve(seg*np.exp(-2j*np.pi*f*t),g,'same')[L:L+n]
g18=kern(0.018); g10=kern(0.010)
def lev(x,f,bars,beat,g=g18):
    return 10*np.log10(np.mean([np.abs(demod(x,f,int((b-1)*BAR+beat*BEAT),8,g)[0])**2 for b in bars])+1e-20)
def decay(label,f0,bars,dbars,beats,K=6):
    print(f"\n{label}: level in dB of each overtone at beats {beats} (orig / drum-only bars in brackets), then fade rate dB/s")
    for k in range(1,K+1):
        L=[lev(o,k*f0,bars,b) for b in beats]; D=[lev(o,k*f0,dbars,b) for b in beats]
        ts=np.array(beats)*BEAT/SR; rate=-np.polyfit(ts,L,1)[0]
        print(f"  h{k} {k*f0:6.1f} Hz: "+" ".join(f"{l:6.1f}[{d:4.0f}]" for l,d in zip(L,D))+f"   fade {rate:5.1f} dB/s")
if __name__=="__main__":
    decay("final A1, odd bars 13-19",55.0,(13,15,17,19),(21,23,25,27),[3.42,3.52,3.62,3.72,3.82,3.92])
    decay("final G2, bars 14,18",98.0,(14,18),(22,26),[3.42,3.52,3.62,3.72,3.82,3.92],K=4)
    decay("bar-start E2, bars 5,7",82.41,(5,7),(1,3),[0.30,0.38,0.46,0.54,0.62,0.70])
    decay("bar-start E2, bars 13,15,17,19",82.41,(13,15,17,19),(21,23,25,27),[0.30,0.38,0.46,0.54,0.62,0.70])
    decay("D2 at step 3, bars 5,7 (0.75 on)",73.42,(5,7),(1,3),[0.82,0.88,0.94,1.00,1.06,1.12,1.2,1.3],K=4)
    decay("D2 riff, odd bars 13-19",73.42,(13,15,17,19),(21,23,25,27),[3.06,3.12,3.18,3.24,3.28],K=4)
    decay("B1 riff, odd bars 13-19",61.74,(13,15,17,19),(21,23,25,27),[2.56,2.62,2.68,2.74,2.78],K=4)
    # onset fit for the final A1
    t0,t1=3.20,3.56; n=int((t1-t0)*BEAT); hop=221
    def track(x,bars,f):
        zs=[demod(x,f,int((b-1)*BAR+t0*BEAT),n,g10) for b in bars]
        p=np.mean([np.abs(z)**2 for z in zs],0); d=np.mean([z[1:]*np.conj(z[:-1]) for z in zs],0)
        return p[:-1:hop], (1200*np.log2((f+np.angle(d)*SR/(2*np.pi))/f))[::hop]
    T={k:track(o,(13,15,17,19),55.0*k) for k in (2,3)}
    for k in (2,3):
        p,c=T[k]; print(f"\norig final A1 h{k}: 5 ms steps from beat {t0}; level dB re max, cents")
        print("  "+" ".join(f"{10*np.log10(v/p.max()):4.0f}" for v in p)); print("  "+" ".join(f"{v:4.0f}" if pv>p.max()*0.03 else "   ." for v,pv in zip(c,p)))
    def synth(ton,depth,tau,att,prev=True):
        N=int(1.2*BEAT); t=np.arange(N)/SR-(ton-3.0)*BEAT/SR; x=np.zeros(N)
        on=t>=0; fc=np.where(on,depth*np.exp(-np.maximum(t,0)/tau),0); ph=2*np.pi*np.cumsum(np.where(on,55.0*2**(fc/1200),0))/SR
        env=np.clip(t/att,0,1)
        for k,a in ((1,0),(2,-4),(3,-11),(4,-15)): x+=10**(a/20)*np.sin(k*ph)*env
        if prev:   # the D2 before it, released at the new note's start
            tp=np.arange(N)/SR; e=np.where(t<0,1,np.exp(-np.maximum(t,0)/0.03))
            for k,a in ((1,0),(2,-6),(3,-14)): x+=10**(a/20)*np.sin(2*np.pi*73.42*k*tp)*e
        return x
    def trk(x,f):
        z=demod(np.concatenate([np.zeros(BAR),x,np.zeros(BAR)]),f,int(BAR+(t0-3.0)*BEAT),n,g10); p=np.abs(z)**2; d=z[1:]*np.conj(z[:-1])
        return p[:-1:hop],(1200*np.log2((f+np.angle(d)*SR/(2*np.pi))/f))[::hop]
    best=[]
    for ton,depth,tau,att in itertools.product((3.28,3.29,3.30,3.31,3.32,3.33),(-50,-100,-150,-200,-250,-300,-400),(0.008,0.012,0.016,0.022,0.03,0.045),(0.004,0.010,0.020)):
        x=synth(ton,depth,tau,att); e=0
        for k in (2,3):
            p,c=T[k]; pm,cm=trk(x,55.0*k); w=(p/p.max()); wm=pm/pm.max(); sel=(w>0.05)&(wm>0.05)
            e+=np.sum(np.minimum(w,wm)[sel]*np.abs(c[sel]-cm[sel]))/np.sum(np.minimum(w,wm)[sel])+12*np.mean(np.abs(np.sqrt(w)-np.sqrt(wm)))*10
        best.append((e,ton,depth,tau,att))
    best.sort(); print("\nbest onset fits (error, start beat, slide depth in cents, time constant s, attack s):"); [print("  ",tuple(round(v,3) for v in b)) for b in best[:8]]
    e,ton,depth,tau,att=best[0]; x=synth(ton,depth,tau,att)
    for k in (2,3):
        pm,cm=trk(x,55.0*k); print(f"model h{k}: "+" ".join(f"{10*np.log10(v/pm.max()+1e-9):4.0f}" for v in pm)); print("          "+" ".join(f"{v:4.0f}" if pv>pm.max()*0.03 else "   ." for v,pv in zip(cm,pm)))
