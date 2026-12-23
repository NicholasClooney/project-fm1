# where does a recreation differ from the original? signed level difference (recreation minus original, dB) and mean absolute difference, per frequency band and section
# usage: banddiff.py <track> <bar samples> <recreation.wav> <sections like 5-12,13-20>
import sys, numpy as np, soundfile as sf, librosa
nm,BAR,rec,secs=sys.argv[1],int(sys.argv[2]),sys.argv[3],sys.argv[4]
SR=44100; o=sf.read(f'/home/user/sa/audio/sabgm_{nm}.wav')[0].mean(1); r=sf.read(rec)[0].mean(1)
M=librosa.filters.mel(sr=SR,n_fft=2048,n_mels=80,fmin=30,fmax=11000); fc=librosa.mel_frequencies(n_mels=80,fmin=30,fmax=11000)
def lm(x): return 10*np.log10(M@(np.abs(librosa.stft(x.astype(np.float32),n_fft=2048,hop_length=441,center=False))**2)+1e-7)
edges=[30,90,180,350,700,1400,2800,5600,11000]
print("section      "+" ".join(f"{a:>5d}-{b:<5d}" for a,b in zip(edges[:-1],edges[1:]))+"   (each cell: level difference / mean absolute difference, dB)")
for s in secs.split(','):
    a,b=map(int,s.split('-')); A=np.maximum(lm(o[(a-1)*BAR:b*BAR]),-45); B=np.maximum(lm(r[(a-1)*BAR:b*BAR]),-45); n=min(A.shape[1],B.shape[1]); A=A[:,:n]; B=B[:,:n]
    row=[]
    for lo,hi in zip(edges[:-1],edges[1:]):
        k=(fc>=lo)&(fc<hi); pa=10*np.log10((10**(A[k]/10)).mean()); pb=10*np.log10((10**(B[k]/10)).mean()); row.append(f"{pb-pa:+5.1f}/{np.abs(A[k]-B[k]).mean():4.1f}")
    print(f"bars {a:2d}-{b:<2d}   "+"  ".join(row))
