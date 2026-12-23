import sys, numpy as np, soundfile as sf
def profile(x,sr,f0,nh=10,search=0.03):
    n=len(x); pad=1<<int(np.ceil(np.log2(n*4)))
    S=np.abs(np.fft.rfft(x*np.hanning(n),pad)); f=np.fft.rfftfreq(pad,1/sr)
    # refine f0
    k=(f>f0*(1-search))&(f<f0*(1+search)); f0r=f[k][np.argmax(S[k])]
    out=[]
    for h in range(1,nh+1):
        k=(f>h*f0r*(1-search/ max(1,h**0.5)))&(f<h*f0r*(1+search/max(1,h**0.5)))
        if not k.any() or h*f0r>sr/2: out.append(-99); continue
        out.append(20*np.log10(S[k].max()+1e-12))
    out=np.array(out); return f0r, out-out.max()
if __name__=='__main__':
    wav=sys.argv[1]; t0=float(sys.argv[2]); t1=float(sys.argv[3]); f0=float(sys.argv[4])
    y,sr=sf.read(wav); m=y.mean(1) if y.ndim>1 else y
    f0r,p=profile(m[int(t0*sr):int(t1*sr)],sr,f0)
    print(f"f0={f0r:.1f} harmonics dB: "+" ".join(f"{v:.0f}" for v in p))
