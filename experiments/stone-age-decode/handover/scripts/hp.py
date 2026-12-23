import numpy as np, librosa, soundfile as sf
for n in ['s1','b0','b1','t0','t1','f0','f1','d0','d1','d2']:
    y, sr = sf.read(f'/home/user/sa/audio/sabgm_{n}.wav'); m = y.mean(1)
    y22 = librosa.resample(m, orig_sr=sr, target_sr=22050)
    S = librosa.stft(y22, n_fft=2048, hop_length=512)
    H, P = librosa.decompose.hpss(S, margin=2.0)
    eh = (np.abs(H)**2).sum(); ep=(np.abs(P)**2).sum(); et=(np.abs(S)**2).sum()
    on = librosa.onset.onset_detect(y=y22, sr=22050)
    flat = librosa.feature.spectral_flatness(y=y22).mean()
    # loop detection: autocorrelation of chroma over long lags
    ch = librosa.feature.chroma_cqt(y=y22, sr=22050, hop_length=2048)
    T = ch.shape[1]; best=[]
    for lag in range(int(8*22050/2048), T//2):
        a = ch[:, :T-lag]; b = ch[:, lag:]
        c = (a*b).sum()/np.sqrt((a*a).sum()*(b*b).sum())
        best.append((c, lag*2048/22050))
    best.sort(reverse=True)
    print(f"{n}: harm={eh/et:.2f} perc={ep/et:.2f} onsets/s={len(on)/(len(y22)/22050):.1f} flat={flat:.4f} top self-sim lags: "+", ".join(f"{l:.1f}s({c:.3f})" for c,l in best[:4]))
