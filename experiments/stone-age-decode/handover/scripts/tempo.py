import sys, numpy as np, librosa, soundfile as sf
n = sys.argv[1]
y, sr = sf.read(f'/home/user/sa/audio/sabgm_{n}.wav'); m = y.mean(1)
hop=64
S = np.abs(librosa.stft(m, n_fft=1024, hop_length=hop))
flux = np.maximum(0, np.diff(np.log1p(100*S), axis=1)).sum(0)
flux = flux - np.convolve(flux, np.ones(200)/200, mode='same'); flux=np.maximum(flux,0)
fps = sr/hop
# comb search over bpm and phase: sum flux at 16th-note positions
best=[]
t = np.arange(len(flux))/fps
for bpm in np.arange(60, 200, 0.02):
    per = 60/bpm/4  # 16th
    ph = (t % per)/per
    c = np.abs((flux*np.exp(2j*np.pi*ph)).sum())/flux.sum()
    best.append((c,bpm))
best.sort(reverse=True)
seen=[]
for c,b in best:
    if all(abs(b-s)>0.5 for s in seen):
        seen.append(b); print(f"bpm {b:.2f} score {c:.3f}")
    if len(seen)>=6: break
bpm = seen[0]; per=60/bpm/4
ph = np.angle((flux*np.exp(2j*np.pi*(t%per)/per)).sum())/(2*np.pi)*per
print('16th period', per, 'phase offset (s)', ph % per)
