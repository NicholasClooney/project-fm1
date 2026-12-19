"""Quick band-energy / onset overview of the first seconds of a track."""
import sys
from .common import *
from scipy.signal import stft



def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "sabgm_t0.wav"
    dur = float(sys.argv[2]) if len(sys.argv) > 2 else 9
    x = load(name, dur).mean(1)
    f, t, Z = stft(x, SR, nperseg=512, noverlap=512 - 110)  # ~5 ms hop
    P = np.abs(Z) ** 2
    edges = [0, 150, 300, 600, 1200, 2400, 5000, 11025]
    B = np.array([P[(f >= a) & (f < b)].sum(0) for a, b in zip(edges[:-1], edges[1:])])
    Bdb = 10 * np.log10(B + 1e-9)
    flux = np.maximum(np.diff(Bdb, axis=1), 0).sum(0)
    pk = [i for i in range(2, len(flux) - 2) if flux[i] == flux[i-2:i+3].max() and flux[i] > 12]
    print("edges", edges)
    for i in pk:
        print("%.3f flux %.0f  " % (t[i+1], flux[i]) + " ".join("%5.0f" % v for v in Bdb[:, i+3]))


if __name__ == "__main__":
    main()
