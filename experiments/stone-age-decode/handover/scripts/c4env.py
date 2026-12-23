import sys, numpy as np, soundfile as sf, scipy.signal as ss
from scipy.optimize import nnls
y,sr=sf.read('/home/user/sa/audio/sabgm_t1.wav'); BAR=105808
R=y[:,1]; L=y[:,0]
def env(x,f0,bw):
    t=np.arange(len(x))/sr; z=x*np.exp(-2j*np.pi*f0*t); sos=ss.butter(4,bw/(sr/2),output='sos'); return np.abs(ss.sosfiltfilt(sos,z))
f0=float(sys.argv[1]); bw=float(sys.argv[2]); bars=[int(b) for b in sys.argv[3].split(',')]
E=env(R,f0,bw)
step=441
base=np.concatenate([E[2*BAR:4*BAR]]*14)[:len(E)]   # bars 3-4 tiled
for b in bars:
    a=(b-1)*BAR; e=E[a:a+BAR][::step]; eb=base[a:a+BAR][::step]
    r=np.sqrt(np.maximum(e**2-eb**2,0))
    # NNLS: r(t) = sum a_i h(t-t_i), h = exp decay tau, grid 10 ms
    n=len(r); tau=float(0.12); h=np.exp(-np.arange(n)*0.01/tau)
    A=np.zeros((n,n)); 
    for i in range(n): A[i:,i]=h[:n-i]
    x,_=nnls(A,r)
    # merge adjacent
    hits=[]
    i=0
    while i<n:
        if x[i]>0.004:
            j=i; s=0; c=0
            while j<n and x[j]>0.0015: s+=x[j]; c+=x[j]*j; j+=1
            hits.append((c/s*0.01,s)); i=j
        else: i+=1
    mx=max(s for _,s in hits) if hits else 1
    print(f"bar {b}: "+" ".join(f"{t:.2f}({20*np.log10(s/mx):.0f})" for t,s in hits if s>mx*0.12))
