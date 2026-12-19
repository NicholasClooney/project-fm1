"""Does the first hit recur as the same waveform at a different speed/gain?  Template is resampled over a ratio grid, then slid over the track (normalised xcorr)."""
import sys
from .common import *
from .xcorr import ncc, peaks
from scipy.signal import resample, butter, sosfiltfilt

def band(x, lo=None, hi=None):
    if lo and hi: sos = butter(4, [lo, hi], "band", fs=SR, output="sos")
    elif lo: sos = butter(4, lo, "high", fs=SR, output="sos")
    else: sos = butter(4, hi, "low", fs=SR, output="sos")
    return sosfiltfilt(sos, x)

if __name__ == "__main__":
    a, b = float(sys.argv[1]), float(sys.argv[2])
    lo = float(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] != "0" else None
    hi = float(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4] != "0" else None
    track = sys.argv[5] if len(sys.argv) > 5 else "sabgm_t0.wav"
    x = load(track, 9 if track == "sabgm_t0.wav" else 30).mean(1)
    if lo or hi: x = band(x, lo, hi)
    tpl = x[int(a*SR):int(b*SR)]
    best = []
    for r in np.exp(np.linspace(np.log(0.5), np.log(2.0), 41)):
        n = int(len(tpl)/r)
        t2 = resample(tpl, n)
        if len(t2) < 200: continue
        c = ncc(x, t2)
        pk = peaks(c, 0.75, n//2)
        for i in pk: best.append((round(float(c[i]), 3), round(i/SR, 3), round(float(r), 3)))
    best.sort(reverse=True)
    seen = []
    for c, t, r in best:
        if any(abs(t-s) < 0.03 for s in seen): continue
        seen.append(t); print(c, "t=%.3f" % t, "ratio=%.2f" % r)
        if len(seen) > 25: break
