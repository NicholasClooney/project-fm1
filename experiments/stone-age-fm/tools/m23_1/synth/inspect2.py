"""Longer look at the reference hit: levels, long-FFT peaks, band envelopes, centroid, sub pitch."""
import numpy as np
from scipy import signal
from . import refmod as R


def main():
    r, x = R.load_ref()
    m = R.mono(x)
    print("len", len(m), "peak", np.abs(m).max(), "dc", m.mean())
    # start/end
    env = np.abs(signal.hilbert(m))
    print("L/R rms", np.sqrt((x**2).mean(0)))
    print("L/R corr", np.corrcoef(x[:,0], x[:,1])[0,1])
    # long-FFT peaks (windowed on 20..110 ms and 4..30ms)
    for a, b in [(0.004, 0.03), (0.03, 0.07), (0.07, 0.12)]:
        seg = m[int(a*r):int(b*r)] * np.hanning(int(b*r)-int(a*r))
        N = 8192
        S = np.abs(np.fft.rfft(seg, N)); f = np.fft.rfftfreq(N, 1/r)
        pk, _ = signal.find_peaks(S, prominence=S.max()*0.08)
        top = pk[np.argsort(S[pk])[-8:]]
        print(a, b, [(int(f[i]), round(float(20*np.log10(S[i]/S.max())),1)) for i in sorted(top)])
    bands = [(0,100),(100,200),(200,400),(400,800),(800,1600),(1600,3200),(3200,6400),(6400,10500)]
    for lo, hi in bands:
        e = R.band_env(m, r, lo, hi, 5)
        print(lo, hi, np.round(20*np.log10(e/ (np.abs(m).max()) +1e-6)).astype(int).tolist())
    # spectral centroid over time
    f, t, S = signal.stft(m, r, nperseg=256, noverlap=224)
    P = np.abs(S)**2
    c = (f[:,None]*P).sum(0)/(P.sum(0)+1e-12)
    print("centroid", np.round(c[::6]).astype(int).tolist())
    # zero crossing based pitch of the lowpassed sub
    sos = signal.butter(4, 200, "low", fs=r, output="sos")
    lo = signal.sosfiltfilt(sos, m)
    ph = np.unwrap(np.angle(signal.hilbert(lo)))
    inst = np.gradient(ph)/(2*np.pi)*r
    print("inst f sub", np.round(inst[::60]).astype(int).tolist())


if __name__ == "__main__":
    main()
