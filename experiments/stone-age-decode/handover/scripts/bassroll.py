import sys, numpy as np, librosa, soundfile as sf
b0=int(sys.argv[1]); b1=int(sys.argv[2])
BAR=423232/4/44100; sw=0.18
y,sr=sf.read('/home/user/sa/audio/sabgm_t1.wav'); m=y.mean(1)
nfft=8192; hop=256
a=max(0,int(((b0-1)*BAR-0.5)*sr)); b=int((b1*BAR+0.5)*sr); seg=m[a:b]
S=np.abs(librosa.stft(seg,n_fft=nfft,hop_length=hop)); f=librosa.fft_frequencies(sr=sr,n_fft=nfft); tt=a/sr+np.arange(S.shape[1])*hop/sr
ref=np.percentile(S,99.9)
names=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']
chars=" .:-=+*#%@"
def lev(fr,k):
    i=int(round(fr/(sr/nfft))); return S[i-1:i+2,k].max(0)
print("      "+"".join(("|"+str(bi).ljust(15)) for bi in range(b0,b1+1)))
for midi in range(52,32,-1):
    f0=440*2**((midi-69)/12)
    row=""
    for bi in range(b0,b1+1):
        for s in range(16):
            t0=(bi-1)*BAR+(s//2)*0.3+(s%2)*sw; t1=(bi-1)*BAR+((s+1)//2)*0.3+((s+1)%2)*sw
            k=(tt>=t0+0.02)&(tt<t1+0.02)
            h=[np.median(lev(f0*j,k)) for j in (1,2,3,4)]
            v=min(h[1],h[2])   # require both 2nd and 3rd harmonic
            d=20*np.log10(v/ref+1e-9)
            row+=chars[int(np.clip((d+42)/42*9,0,9))]
    print(f"{names[midi%12]:2s}{midi//12-1} "+row)
