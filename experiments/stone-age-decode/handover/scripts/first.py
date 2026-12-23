import sys, numpy as np, librosa, soundfile as sf
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
names = ['s1','b0','b1','t0','t1','f0','f1','d0','d1','d2']
KEYS = ['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']
maj = np.array([6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88])
mino = np.array([6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17])
for n in names:
    y, sr = sf.read(f'/home/user/sa/audio/sabgm_{n}.wav')
    L, R = y[:,0], y[:,1]
    mono = y.mean(1)
    side = (L-R)/2
    peak = np.abs(y).max(); rms = np.sqrt((mono**2).mean())
    corr = np.corrcoef(L,R)[0,1]
    # spectral rolloff: highest freq with energy
    S = np.abs(librosa.stft(mono, n_fft=4096, hop_length=1024))
    spec = S.mean(1); f = librosa.fft_frequencies(sr=sr, n_fft=4096)
    c = np.cumsum(spec**2)/np.sum(spec**2)
    roll99 = f[np.searchsorted(c,0.99)]; roll999=f[np.searchsorted(c,0.9999)]
    y22 = librosa.resample(mono, orig_sr=sr, target_sr=22050)
    oenv = librosa.onset.onset_strength(y=y22, sr=22050)
    tempo = librosa.feature.tempo(onset_envelope=oenv, sr=22050, aggregate=None)
    t2 = librosa.beat.beat_track(onset_envelope=oenv, sr=22050)[0]
    chroma = librosa.feature.chroma_cqt(y=y22, sr=22050).mean(1)
    best = max(((np.corrcoef(np.roll(p,k),chroma)[0,1], KEYS[k]+m) for k in range(12) for p,m in ((maj,''),(mino,'m'))))
    tuning = librosa.estimate_tuning(y=y22, sr=22050)
    # leading/trailing silence
    env = np.abs(mono); thr = 1e-3
    nz = np.where(env>thr)[0]
    print(f"{n}: dur={len(mono)/sr:.2f}s peak={peak:.3f} rms={rms:.3f} LRcorr={corr:.3f} side_rms={np.sqrt((side**2).mean()):.4f} roll99={roll99:.0f}Hz roll9999={roll999:.0f}Hz tempo~{np.median(tempo):.1f}/{float(np.atleast_1d(t2)[0]):.1f} key~{best[1]}({best[0]:.2f}) tuning={tuning:+.2f} start={nz[0]/sr:.3f}s end={nz[-1]/sr:.3f}s")
    C = np.abs(librosa.cqt(y22, sr=22050, hop_length=512, fmin=librosa.note_to_hz('C1'), n_bins=84*3, bins_per_octave=36))
    fig, ax = plt.subplots(figsize=(22,8))
    librosa.display.specshow(librosa.amplitude_to_db(C, ref=np.max), sr=22050, hop_length=512, x_axis='time', y_axis='cqt_note', bins_per_octave=36, fmin=librosa.note_to_hz('C1'), ax=ax, vmin=-60)
    ax.set_title(n); ax.set_xlim(0, min(30, len(y22)/22050))
    fig.tight_layout(); fig.savefig(f'/home/user/sa/out/first/cqt_{n}.png', dpi=70); plt.close(fig)
