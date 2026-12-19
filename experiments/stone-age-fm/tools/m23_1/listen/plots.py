"""Plots for the listening files and the final scratch/m23-1-out/LISTEN.md.

Needs matplotlib: ../../scratch/m23-1-out/venv-plot/bin/python -W ignore -m tools.m23_1.listen.plots
Run build.py first. Plots go to scratch/m23-1-out/listen/plots/.
"""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.signal import spectrogram, butter, sosfiltfilt
from ..analysis.common import *

LISTEN = os.path.join(os.path.dirname(OUT), "listen")
PL = os.path.join(LISTEN, "plots")


def rd(name):
    sr, x = wavfile.read(os.path.join(LISTEN, name))
    return x.astype(np.float64) / 32768.0


def wave_spec(name, tmax=None, fmax=6000):
    x = rd(name); m = x.mean(1) if x.ndim > 1 else x
    if tmax: m = m[: int(tmax * SR)]
    t = np.arange(len(m)) / SR
    f, tt, S = spectrogram(m, SR, nperseg=512, noverlap=480, nfft=2048)
    fig, ax = plt.subplots(2, 1, figsize=(10, 5.5), sharex=True, gridspec_kw={"height_ratios": [1, 2]})
    ax[0].plot(t, m, lw=0.5); ax[0].set_ylabel("amplitude")
    ax[1].pcolormesh(tt, f, 10 * np.log10(S + 1e-12), shading="auto", vmin=-110, vmax=-30)
    ax[1].set_ylim(0, fmax); ax[1].set_ylabel("Hz"); ax[1].set_xlabel("s")
    fig.suptitle(name, fontsize=9); fig.tight_layout()
    out = name.replace(".wav", ".png"); fig.savefig(os.path.join(PL, out), dpi=90); plt.close(fig)
    return out


def decay_tracks(name, title, tmax=0.2):
    x = rd(name); m = x.mean(1) if x.ndim > 1 else x
    edges = [(20, 150), (150, 300), (300, 1000), (1000, 3000), (3000, 10000)]
    fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    h = int(0.002 * SR); t = np.arange(0, len(m) - 2 * h, h) / SR
    for lo, hi in edges:
        y = sosfiltfilt(butter(4, [lo, hi], "band", fs=SR, output="sos"), m)
        e = np.array([np.sqrt((y[i:i + 2 * h] ** 2).mean()) for i in range(0, len(y) - 2 * h, h)])
        ax[0].plot(t, 20 * np.log10(e + 1e-5), label="%d-%d Hz" % (lo, hi))
    ax[0].set_xlim(0, tmax); ax[0].set_ylabel("band level (dB)"); ax[0].legend(fontsize=7); ax[0].set_title(title, fontsize=9)
    # strongest partials below 400 Hz, tracked per 10 ms
    nfft = 8192; win = 1024; prev = []
    ts = np.arange(0, tmax, 0.01); tr = []
    lo = sosfiltfilt(butter(4, 400, "low", fs=SR, output="sos"), m)
    fr = np.fft.rfftfreq(nfft, 1 / SR)
    for t0 in ts:
        a = int(t0 * SR); seg = lo[a:a + win]
        if len(seg) < win: tr.append(np.nan); continue
        sp = np.abs(np.fft.rfft(seg * np.hanning(win), nfft)); sel = (fr > 30) & (fr < 200)
        tr.append(fr[sel][np.argmax(sp[sel])] if sp[sel].max() > 0.5 else np.nan)
    ax[1].plot(ts, tr, "o-", ms=3); ax[1].set_ylabel("dominant Hz (30-200)"); ax[1].set_xlabel("s")
    fig.tight_layout(); out = "decay_tracks_" + name.replace(".wav", ".png"); fig.savefig(os.path.join(PL, out), dpi=90); plt.close(fig)
    return out


def main():
    os.makedirs(PL, exist_ok=True)
    plots = []
    for n, t in (("01_original_opening_extracted.wav", 9), ("02b_percussion_above150_separated.wav", 9), ("03a_bass_below150_separated.wav", 9),
                 ("07_residual_separated.wav", 9), ("04_candidate_G_render_synthesized.wav", 9)):
        plots.append((n, wave_spec(n, t)))
    for n in ("05a_single_hit_raw_extracted.wav", "05b_single_hit_percussive_avg_extracted.wav", "05c_single_hit_bass_below300_separated.wav"):
        plots.append((n, wave_spec(n, 0.13, 8000)))
    plots.append(("05a_single_hit_raw_extracted.wav", decay_tracks("05a_single_hit_raw_extracted.wav", "first hit: band levels and dominant low partial")))
    plots.append(("05b_single_hit_percussive_avg_extracted.wav", decay_tracks("05b_single_hit_percussive_avg_extracted.wav", "percussive part (mean of replays): band levels", 0.13)))
    plots.append(("06a_repeats_raw_in_sequence_extracted.wav", wave_spec("06a_repeats_raw_in_sequence_extracted.wav", None, 4000)))
    part = open(os.path.join(LISTEN, "LISTEN.part.md")).read()
    part += "\n".join("- %s: [listen/plots/%s](listen/plots/%s)" % (n, p, p) for n, p in plots) + "\n"
    part += "\nOpen points: whether the bass is a pitched sample or a synthesized sine; the amplitude envelope per replay of the percussive hit.\n"
    open(os.path.join(os.path.dirname(OUT), "LISTEN.md"), "w").write(part)
    print(len(plots), "plots")


if __name__ == "__main__":
    main()
