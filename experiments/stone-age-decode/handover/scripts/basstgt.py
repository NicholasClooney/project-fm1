# Time-resolved harmonic levels + pitch of the bass note from the original (bars 5-8 minus drums-only bars 1-4)
import sys, numpy as np, soundfile as sf, pickle
BAR=105808; sr=44100; N=4096; HOPS=256
o,_=sf.read("/home/user/sa/audio/sabgm_t1.wav"); o=np.concatenate([np.zeros(N),o.mean(1)]); OFF=N
def frames(x,start,nfr):
    w=np.hanning(N); return np.array([np.fft.rfft(x[start+i*HOPS-N//2:start+i*HOPS+N//2]*w,4*N) for i in range(nfr)])
f=np.fft.rfftfreq(4*N,1/sr)
nfr=int(0.75*sr/HOPS)
def analyse(x,bars,f0fn,H=8):
    out=[]
    for b in bars:
        F=np.abs(frames(x,(b-1)*BAR+N,nfr))**2
        P=np.zeros((H,nfr)); FR=np.zeros(nfr)
        for i in range(nfr):
            t=i*HOPS/sr; f0=f0fn(t)
            # refine f0 from harmonic 2 peak (strongest clean)
            for h in range(1,H+1):
                k=(f>h*f0*0.965)&(f<h*f0*1.035); P[h-1,i]=F[i][k].max()
            k=np.where((f>f0*0.93)&(f<f0*1.07))[0]; FR[i]=f[k[F[i][k].argmax()]]
        out.append((P,FR))
    return out
if __name__=='__main__':
    f0fn=lambda t: 82.41*2**(-5.8*np.exp(-max(t,0)/0.075)/12) if t<0.48 else 73.42
    A=analyse(o,[5,6,7,8],f0fn); D=analyse(o,[1,2,3,4],f0fn)
    P=np.median([a[0] for a in A],0); Pd=np.median([d[0] for d in D],0); R=np.maximum(P-Pd,P*0.03)
    ref=R[:, int(0.2*sr/HOPS):int(0.4*sr/HOPS)].sum(0).mean()
    print("t(ms)  f1(Hz)  total  h1..h8 (dB re sustain total; * = drums within 6 dB)")
    FRm=np.median([a[1] for a in A],0)
    for i in range(0,nfr,4):
        print(f"{i*HOPS/sr*1000:5.0f} {FRm[i]:7.1f} {10*np.log10(R[:,i].sum()/ref):6.1f}  "+" ".join(f"{10*np.log10(R[h,i]/ref):6.1f}{'*' if Pd[h,i]>P[h,i]*0.25 else ' '}" for h in range(8)))
    pickle.dump(dict(R=R,ref=ref,FR=FRm,P=P,Pd=Pd),open('/home/user/sa/out/v/basstgt.pkl','wb'))
