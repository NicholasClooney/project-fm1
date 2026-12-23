import sys, numpy as np, librosa, soundfile as sf
sub=sys.argv[1]; b0=int(sys.argv[2]); b1=int(sys.argv[3]); lo=int(sys.argv[4]); hi=int(sys.argv[5]); mode=sys.argv[6] if len(sys.argv)>6 else 'missing'
BAR=105808; sr=44100
o,_=sf.read('/home/user/sa/audio/sabgm_t1.wav'); d,_=sf.read(sub)
a=(b0-1)*BAR-22050; b=b1*BAR+22050
def C(x): return np.abs(librosa.cqt(x[a:b].mean(1),sr=sr,hop_length=256,fmin=librosa.midi_to_hz(lo)*2**(-1/36),n_bins=(hi-lo+1)*3,bins_per_octave=36,filter_scale=0.7))**2
Co=C(o); Cd=C(d)
R=np.sqrt(np.maximum(Co-1.6*Cd,0) if mode=='missing' else np.maximum(Cd-1.6*Co,0))[1::3]; tt=a/sr+np.arange(R.shape[1])*256/sr
ref=np.sqrt(np.percentile(Co[1::3],99.7)); names=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']; chars=" .:-=+*#%@"
def stt(bi,s): return (bi-1)*BAR/sr+(s//2)*0.29991+(s%2)*0.18
print(mode,"      "+"".join(("|"+str(bi).ljust(15)) for bi in range(b0,b1+1)))
for r in range(hi-lo,-1,-1):
    row=""
    for bi in range(b0,b1+1):
        for s in range(16):
            t0=stt(bi,s); t1=stt(bi,s+1) if s<15 else bi*BAR/sr
            k=(tt>=t0+0.02)&(tt<t1-0.005); v=np.median(R[r,k]); dB=20*np.log10(v/ref+1e-9); row+=chars[int(np.clip((dB+30)/30*9,0,9))]
    if any(c in row for c in "=+*#%@"): print(f"{names[(lo+r)%12]:2s}{(lo+r)//12-1} "+row)
