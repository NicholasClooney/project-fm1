"""HPSS + NMF separation of the first seconds of a track. Writes separated stems.

usage: python separate.py [track.wav] [seconds]
Stems go to scratch/m23-1-out/analysis/stems/ (git-ignored, labelled `separated`).
"""
import sys, json
from .common import *
from scipy.signal import stft, istft
from scipy.ndimage import median_filter
from sklearn.decomposition import NMF

NFFT, HOP = 2048, 256


def spec(x):
    f, t, Z = stft(x, SR, nperseg=NFFT, noverlap=NFFT - HOP, boundary="zeros")
    return f, t, Z


def inv(Z, n):
    _, y = istft(Z, SR, nperseg=NFFT, noverlap=NFFT - HOP, boundary=True)
    y = y[:n]
    return np.pad(y, (0, n - len(y)))


def hpss(Z, kh=31, kp=31, power=2):
    S = np.abs(Z)
    H = median_filter(S, size=(1, kh))   # smooth along time -> harmonic
    P = median_filter(S, size=(kp, 1))   # smooth along freq -> percussive
    mh = H**power / (H**power + P**power + 1e-12)
    return Z * mh, Z * (1 - mh)


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "sabgm_t0.wav"
    dur = float(sys.argv[2]) if len(sys.argv) > 2 else 9.0
    tag = name.replace(".wav", "")
    out = os.path.join(OUT, "stems")
    x = load(name, dur)
    n = len(x)
    res = {}
    for ch, nm in ((None, "mid"),):
        sig = x.mean(1)
        f, t, Z = spec(sig)
        Zh, Zp = hpss(Z)
        save(os.path.join(out, f"{tag}_hpss_harmonic.wav"), inv(Zh, n))
        save(os.path.join(out, f"{tag}_hpss_percussive.wav"), inv(Zp, n))
        # band split at 150 Hz on the original
        lo = f < 150
        Zl = Z.copy(); Zl[~lo] = 0
        Zr = Z.copy(); Zr[lo] = 0
        save(os.path.join(out, f"{tag}_band_below150.wav"), inv(Zl, n))
        save(os.path.join(out, f"{tag}_band_above150.wav"), inv(Zr, n))
        # NMF
        S = np.abs(Z)
        K = int(os.environ.get("NMF_K", 8))
        model = NMF(K, init="nndsvda", solver="mu", beta_loss="kullback-leibler", max_iter=600, random_state=0)
        W = model.fit_transform(S + 1e-9); Hh = model.components_
        V = W @ Hh + 1e-12
        info = []
        for k in range(K):
            mask = np.outer(W[:, k], Hh[k]) / V
            y = inv(Z * mask, n)
            save(os.path.join(out, f"{tag}_nmf{K}_c{k}.wav"), y)
            cen = float((W[:, k] * f).sum() / W[:, k].sum())
            pk = f[int(np.argmax(W[:, k]))]
            act = Hh[k] / Hh[k].max()
            # onset times: rising edges of activation
            d = np.diff(act, prepend=0)
            on = [round(float(t[i]), 3) for i in range(1, len(d) - 1) if d[i] > 0.15 and d[i] >= d[i-1] and d[i] >= d[i+1]]
            info.append({"comp": k, "centroid_hz": round(cen), "peak_hz": round(float(pk)), "rms": round(float(y.std()), 4), "onsets": on[:24]})
        res = {"track": name, "K": K, "components": info}
    with open(os.path.join(OUT, f"{tag}_nmf{K}.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    for c in res["components"]:
        print(c["comp"], "cen", c["centroid_hz"], "peak", c["peak_hz"], "rms", c["rms"], "n_on", len(c["onsets"]), c["onsets"][:12])


if __name__ == "__main__":
    main()
