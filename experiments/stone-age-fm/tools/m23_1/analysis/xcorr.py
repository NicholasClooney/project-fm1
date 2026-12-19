"""Normalised cross-correlation of a template (first hit) against tracks."""
import sys, glob
from .common import *
from scipy.signal import fftconvolve

def ncc(sig, tpl):
    n = len(tpl)
    t = tpl - tpl.mean(); tn = np.sqrt((t**2).sum())
    num = fftconvolve(sig, t[::-1], mode="valid")
    cs = np.concatenate([[0], np.cumsum(sig)]); cs2 = np.concatenate([[0], np.cumsum(sig**2)])
    s = cs[n:] - cs[:-n]; s2 = cs2[n:] - cs2[:-n]
    var = s2 - s**2 / n
    return num / (tn * np.sqrt(np.maximum(var, 1e-12)))

def peaks(c, thr, gap):
    idx = np.where(c > thr)[0]; out = []
    for i in idx[np.argsort(-c[idx])]:
        if all(abs(i - j) > gap for j in out): out.append(i)
    return sorted(out)

if __name__ == "__main__":
    a, b = float(sys.argv[1]), float(sys.argv[2])
    thr = float(sys.argv[3]) if len(sys.argv) > 3 else 0.8
    x0 = load("sabgm_t0.wav").mean(1)
    tpl = x0[int(a*SR):int(b*SR)]
    for f in sorted(glob.glob(os.path.join(BGM, "*.wav"))):
        nm = os.path.basename(f)
        x = load(nm).mean(1)
        c = ncc(x, tpl)
        p = peaks(c, thr, len(tpl))
        print(nm, "best %.3f" % c.max(), "hits>=%.2f:" % thr, [(round(i/SR,3), round(c[i],2)) for i in p[:12]])
