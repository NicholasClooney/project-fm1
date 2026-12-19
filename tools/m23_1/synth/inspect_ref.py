"""Print a quick look at the reference hit: envelope, per-band energy, spectral peaks over time."""
import sys
import numpy as np
from scipy.io import wavfile
from scipy import signal

from . import refmod



def main():
    D = refmod.REF_DIR
    if len(sys.argv) > 1:
        D = sys.argv[1]
    for f in ["hit1_raw_mid_extracted.wav", "hit1_raw_stereo_extracted.wav",
              "hit1_sub_below300_separated.wav", "hit1_click_above300_median_of_replays_extracted.wav"]:
        r, x = wavfile.read(D + f)
        print(f, r, x.shape, x.dtype, round(len(x) / r, 4), np.abs(x).max())
    r, x = wavfile.read(D + "hit1_raw_mid_extracted.wav")
    x = x.astype(float)
    m = x.mean(1) if x.ndim > 1 else x
    m /= np.abs(m).max()
    h = int(r * 0.004)
    print("rms/4ms", [round(float(np.sqrt((m[i:i + h] ** 2).mean())), 3) for i in range(0, len(m) - h, h)])
    f, t, S = signal.spectrogram(m, r, nperseg=256, noverlap=192)
    S = 10 * np.log10(S + 1e-12)
    for i in range(0, len(t), 2):
        row = S[:, i]
        top = np.argsort(row)[-4:]
        print(round(t[i], 3), [int(f[j]) for j in sorted(top)], round(row.max(), 1))


if __name__ == "__main__":
    main()
