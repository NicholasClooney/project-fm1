import sys, numpy as np, librosa, soundfile as sf
o,sr=sf.read(sys.argv[1]); r,_=sf.read(sys.argv[2]); off=float(sys.argv[3]); lo=float(sys.argv[4]); hi=float(sys.argv[5]); bars=[int(x) for x in sys.argv[6:]]
BAR=423232/4/44100; sw=0.18
f=librosa.fft_frequencies(sr=sr,n_fft=1024); fps=sr/128; k=(f>=lo)&(f<hi)
E=lambda x: (np.abs(librosa.stft(x.mean(1),n_fft=1024,hop_length=128))**2)[k].sum(0)
Eo=E(o); Er=E(r)
def lv(X,bi,s):
    t0=(bi-1)*BAR+(s//2)*0.3+(s%2)*sw; a=max(0,int((t0-0.01)*fps)); b=int((t0+0.10)*fps); return 10*np.log10(X[a:b].max()+1e-12)
for bi in bars:
    print(f"bar {bi:2d}: "+" ".join(f"{lv(Eo,bi,s):3.0f}/{lv(Er,bi,s)-off-lv(Eo,bi,s):+3.0f}" for s in range(16)))
