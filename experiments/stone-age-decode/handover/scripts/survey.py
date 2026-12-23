# quick survey of every shortlist track: length, level, tempo (from onset autocorrelation), spectrum balance, how much of the track is percussion only
import sys, numpy as np, soundfile as sf, librosa
names=['t1','t0','s1','b0','b1','f0','f1','d0','d1','d2']
for nm in names:
    x,sr=sf.read(f'/home/user/sa/audio/sabgm_{nm}.wav'); m=x.mean(1)
    oenv=librosa.onset.onset_strength(y=m.astype(np.float32),sr=sr,hop_length=256)
    ac=librosa.autocorrelate(oenv,max_size=int(8*sr/256)); ac/=ac[0]
    lags=np.arange(len(ac))*256/sr
    # beat period candidates 0.3-1.0 s
    sel=(lags>0.3)&(lags<1.0); i=np.argmax(ac[sel])+np.argmax(sel); per=lags[i]
    # bar candidates: strongest autocorrelation peak between 1.5 and 4.5 s
    sel2=(lags>1.5)&(lags<4.5); j=np.argmax(ac[sel2])+np.argmax(sel2)
    S=np.abs(librosa.stft(m.astype(np.float32),n_fft=4096,hop_length=1024))**2; f=librosa.fft_frequencies(sr=sr,n_fft=4096)
    bands=[(30,120),(120,400),(400,1200),(1200,4000),(4000,12000)]; tot=S.sum()
    bal=" ".join(f"{10*np.log10(S[(f>=lo)&(f<hi)].sum()/tot):5.1f}" for lo,hi in bands)
    side=10*np.log10(((x[:,0]-x[:,1])**2).mean()/((x[:,0]+x[:,1])**2).mean()+1e-12)
    print(f"{nm}: {len(m)/sr:6.1f} s  rms {20*np.log10(np.sqrt((m**2).mean())):5.1f} dB  beat~{per:.3f}s ({60/per:5.1f} bpm, ac {ac[i]:.2f})  bar-ish {lags[j]:.3f}s (ac {ac[j]:.2f})  bands dB {bal}  side/mid {side:5.1f} dB")
