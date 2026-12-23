# generic tone score for any track: mean absolute difference of log-mel spectra (dB) between the original and a recreation, per section.
# 100% = as close as the original is to its own repeat of that section; 0% = the drum layer alone (no pitched parts).
# usage: score2.py <track> <bar samples> <recreation.wav> <drums.wav> <sections like 5-8:9-12,13-16:17-20,21-24:25-28>
import sys, numpy as np, soundfile as sf, librosa
nm,BAR,rec,drm,secs=sys.argv[1],int(sys.argv[2]),sys.argv[3],sys.argv[4],sys.argv[5]
SR=44100; o=sf.read(f'/home/user/sa/audio/sabgm_{nm}.wav')[0].mean(1); r=sf.read(rec)[0].mean(1); d=sf.read(drm)[0].mean(1)
M=librosa.filters.mel(sr=SR,n_fft=2048,n_mels=80,fmin=30,fmax=11000)
def lm(x): return 10*np.log10(M@(np.abs(librosa.stft(x.astype(np.float32),n_fft=2048,hop_length=441,center=False))**2)+1e-7)
def dist(a,b): n=min(a.shape[1],b.shape[1]); A=np.maximum(a[:,:n],-45); B=np.maximum(b[:,:n],-45); return float(np.abs(A-B).mean())
def seg(x,a,b): return lm(x[(a-1)*BAR:b*BAR])
tot=[]
for s in secs.split(','):
    p,q=s.split(':'); a,b=map(int,p.split('-')); c,e=map(int,q.split('-'))
    floor=dist(seg(o,a,b),seg(o,c,e)); dr=0.5*(dist(seg(o,a,b),seg(r,a,b))+dist(seg(o,c,e),seg(r,c,e))); base=0.5*(dist(seg(o,a,b),seg(d,a,b))+dist(seg(o,c,e),seg(d,c,e)))
    pct=100*(base-dr)/(base-floor); tot.append(pct)
    print(f"bars {a}-{e}: recreation {dr:.2f} dB | drums alone {base:.2f} dB | original vs its own repeat {floor:.2f} dB | score {pct:.0f}%")
print('mean score %.0f%%'%np.mean(tot))
