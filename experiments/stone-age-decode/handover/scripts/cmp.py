import sys, numpy as np, librosa, soundfile as sf
# cmp.py orig.wav render.wav : per-section spectral comparison
o,sr=sf.read(sys.argv[1]); r,_=sf.read(sys.argv[2])
BAR=423232/4/44100
om=o.mean(1); rm=r.mean(1)
n=min(len(om),len(rm)); 
# global alignment via onset-envelope xcorr
def oenv(x): 
    S=np.abs(librosa.stft(x,n_fft=1024,hop_length=128)); return np.maximum(0,np.diff(np.log1p(100*S),axis=1)).sum(0)
eo=oenv(om[:n]); er=oenv(rm[:n])
c=np.correlate(eo[:20000]-eo[:20000].mean(), er[:20000]-er[:20000].mean(),'full'); mid=20000-1; w=40; lag=(np.argmax(c[mid-w:mid+w+1])-w)*128/sr
print(f"render lag vs original: {lag*1000:.0f} ms (positive = render early)")
sh=int(round(lag*sr))
if sh>0: rm2=np.concatenate([np.zeros(sh),rm]); r2=np.concatenate([np.zeros((sh,2)),r])
else: rm2=rm[-sh:]; r2=r[-sh:]
n=min(len(om),len(rm2)); om=om[:n]; rm2=rm2[:n]
# loudness match
g=np.sqrt((om**2).mean()/(rm2**2).mean()); print(f"gain to match RMS: {20*np.log10(g):+.1f} dB")
rm2=rm2*g
bands=[(40,80),(80,125),(125,200),(200,315),(315,500),(500,800),(800,1250),(1250,2000),(2000,3150),(3150,5000),(5000,8000),(8000,11000)]
def bandenv(x):
    S=np.abs(librosa.stft(x,n_fft=4096,hop_length=1024))**2; f=librosa.fft_frequencies(sr=sr,n_fft=4096)
    return np.array([S[(f>=lo)&(f<hi)].sum(0) for lo,hi in bands])
Bo=bandenv(om); Br=bandenv(rm2); fps=sr/1024
def cq(x): return np.abs(librosa.cqt(x,sr=sr,hop_length=1024,fmin=librosa.note_to_hz('C1'),n_bins=96,bins_per_octave=12))
Co=cq(om); Cr=cq(rm2)
secs=[('bars 1-4',1,4),('bars 5-8',5,8),('bars 9-12',9,12),('bars 13-16',13,16),('bars 17-20',17,20),('bars 21-28',21,28),('ALL',1,28)]
print("section      | band level diff render-orig dB: "+" ".join(f"{lo}" for lo,hi in bands)+" | env-corr per band (avg) | CQT cosine | chroma corr")
for name,b0,b1 in secs:
    a=int((b0-1)*BAR*fps); b=min(int(b1*BAR*fps),Bo.shape[1],Br.shape[1])
    d=10*np.log10((Br[:,a:b].mean(1)+1e-12)/(Bo[:,a:b].mean(1)+1e-12))
    ec=[np.corrcoef(np.sqrt(Bo[i,a:b]),np.sqrt(Br[i,a:b]))[0,1] for i in range(len(bands))]
    x=np.log1p(30*Co[:,a:b]).ravel(); y=np.log1p(30*Cr[:,a:b]).ravel(); cs=(x*y).sum()/np.sqrt((x*x).sum()*(y*y).sum())
    cho=np.array([Co[i::12,a:b].sum(0) for i in range(12)]); chr_=np.array([Cr[i::12,a:b].sum(0) for i in range(12)])
    cc=np.corrcoef(cho.ravel(),chr_.ravel())[0,1]
    print(f"{name:12s} | "+" ".join(f"{v:+4.0f}" for v in d)+" | "+" ".join(f"{v:.2f}" for v in ec)+f" (avg {np.mean(ec):.2f}) | {cs:.3f} | {cc:.3f}")
if len(sys.argv)>3:
    sf.write(sys.argv[3], (r2[:n]*g if sh>0 else r[-sh:][:n]*g), sr)
