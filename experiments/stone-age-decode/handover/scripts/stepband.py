import sys, numpy as np, librosa, soundfile as sf
o,sr=sf.read(sys.argv[1]); r,_=sf.read(sys.argv[2]); b0=int(sys.argv[3]); b1=int(sys.argv[4]); off=float(sys.argv[5])
bands=[tuple(map(float,x.split('-'))) for x in sys.argv[6:]]
BAR=423232/4/44100; sw=0.18
def E(x):
    S=np.abs(librosa.stft(x.mean(1),n_fft=1024,hop_length=128))**2; return S
So=E(o); Sr=E(r); f=librosa.fft_frequencies(sr=sr,n_fft=1024); fps=sr/128
for lo,hi in bands:
    k=(f>=lo)&(f<hi)
    print(f"band {lo:.0f}-{hi:.0f}: per step orig dB / (render-orig)")
    for bi in range(b0,b1+1):
        row=[]
        for s in range(16):
            t0=(bi-1)*BAR+(s//2)*0.3+(s%2)*sw; a=max(0,int((t0-0.01)*fps)); b=int((t0+0.10)*fps)
            eo=10*np.log10(So[k,a:b].sum(0).max()+1e-12); er=10*np.log10(Sr[k,a:b].sum(0).max()+1e-12)-off
            row.append(f"{s:x}:{eo:.0f}/{er-eo:+.0f}")
        print(f"  bar {bi}: "+" ".join(row))
