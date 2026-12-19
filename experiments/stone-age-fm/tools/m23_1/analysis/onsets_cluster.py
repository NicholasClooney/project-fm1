"""Detect onsets in the percussive stem and compare their waveforms pairwise (normalised xcorr, small lag search)."""
import sys, json
from .common import *
from scipy.signal import butter, sosfiltfilt

def onsets(y, hop=110, thr=2.0):
    # high-passed envelope flux in dB, picks local maxima
    hi = sosfiltfilt(butter(2, 150, "high", fs=SR, output="sos"), y)
    e = np.array([np.sqrt((hi[i:i+hop*2]**2).mean()) for i in range(0, len(hi)-hop*2, hop)])
    ed = 20*np.log10(e+1e-4)
    d = np.diff(ed, prepend=ed[0])
    d = np.maximum(d, 0)
    d2 = d[:-1] + d[1:]
    d2 = np.append(d2, 0)
    pk = [i for i in range(2, len(d2)-2) if d2[i] == d2[i-2:i+3].max() and d2[i] > 6]
    return [i*hop for i in pk], d2

def ncc_lag(a, b, maxlag=40):
    best = (-2, 0)
    for l in range(-maxlag, maxlag+1):
        if l >= 0: A, B = a[l:], b[:len(b)-l]
        else: A, B = a[:len(a)+l], b[-l:]
        if A.std() < 1e-6 or B.std() < 1e-6: continue
        r = np.corrcoef(A, B)[0, 1]
        if r > best[0]: best = (r, l)
    return best

if __name__ == "__main__":
    stem = sys.argv[1]; win = float(sys.argv[2]) if len(sys.argv) > 2 else 0.05
    sr, y = wavfile.read(stem); y = y.astype(float)/32768
    on, _ = onsets(y)
    W = int(win*SR)
    print("onsets", [round(o/SR, 3) for o in on])
    segs = [y[o:o+W] for o in on]
    n = len(on); M = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            if len(segs[i]) == W and len(segs[j]) == W: M[i, j] = ncc_lag(segs[i], segs[j])[0]
    np.save(os.path.join(OUT, "onset_ncc.npy"), M)
    for i in range(n):
        o = np.argsort(-M[i])[1:4]
        print("%.3f" % (on[i]/SR), [(round(on[j]/SR, 3), round(M[i, j], 2)) for j in o])
