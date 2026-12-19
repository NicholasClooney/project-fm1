"""Plots for the M24 report. Needs matplotlib (not in the marinas venv):

    ../m23-1-out/venv-plot/bin/python -m tools.m24.analysis.plots [--out DIR]

Writes PNGs to `scratch/m24-out/analysis/plots/` (git-ignored). Run `analysis.evidence`, `analysis.accent` and
`synth.fit` first; the synth overlays render the layers from `synth/params`.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.signal import stft

from .. import paths
from ..synth import fit as F
from ..synth import layers as L
from . import evidence as E
from . import source as S

SR = S.SR


def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def spec(ax, sig, t0, fmax=10000, nper=128, t_span=(-0.02, 0.15), vmin=-95, vmax=-35, title=""):
    f, t, Z = stft(sig, SR, nperseg=nper, noverlap=nper - 8, nfft=1024)
    m = f <= fmax
    ax.pcolormesh((t - t0) * 1000, f[m], 20 * np.log10(2 * np.abs(Z[m]) + 1e-5), vmin=vmin, vmax=vmax, shading="auto")
    ax.set_xlim(t_span[0] * 1000, t_span[1] * 1000)
    ax.set_title(title, fontsize=9)


def synth_hit(lp, n, sr=SR, names=L.LAYERS):
    return L.render_hit({k: lp[k] for k in names}, n, sr)


def fig_anatomy(x, on, out, plt, bands_json):
    fig, ax = plt.subplots(2, 3, figsize=(18, 8))
    i0 = max(0, int((on - 0.03) * SR))
    pre = on - i0 / SR
    for c, (nm, ch) in enumerate((("L", x[:, 0]), ("R", x[:, 1]), ("mid", x.mean(1)))):
        seg = ch[i0:i0 + int(0.25 * SR)]
        spec(ax[0, c], seg, pre, 1500, 441, (-0.0165, 0.15), -95, -30, f"{nm}: 0-1.5 kHz (20 ms window)")
        spec(ax[1, c], seg, pre, 10000, 64, (-0.0165, 0.15), -95, -40, f"{nm}: 0-10 kHz (3 ms window)")
        for a in ax[:, c]:
            a.axvline(0, color="w", lw=0.8, ls="--")      # click onset
            a.axvline(-12, color="c", lw=0.8, ls="--")    # bass note start
            a.axvline(100, color="r", lw=0.8, ls="--")    # hit and bass end
    ax[0, 0].text(1, 1350, "click onset", color="w", fontsize=7)
    ax[0, 0].text(-11, 1250, "bass start", color="c", fontsize=7)
    ax[0, 0].text(101, 1350, "end ~100 ms", color="r", fontsize=7)
    fig.tight_layout()
    fig.savefig(out / "01-hit1-spectrograms.png", dpi=70)
    plt.close(fig)
    fig, ax = plt.subplots(1, 2, figsize=(14, 5))
    t = np.arange(30) * 5 + 2.5
    for c, ch in enumerate(("L", "R")):
        for b in E.BANDS:
            ax[c].plot(t - 17, bands_json[f"{ch}.{b[0]}"], label=f"{b[0]} {b[1]}-{b[2]} Hz")
        ax[c].set_title(f"band rms, {ch}, hit 1 (time from file start - 17 ms = click onset); 8-bit floor near -55 dB")
        ax[c].set_xlabel("ms from click onset")
        ax[c].set_ylabel("dB")
        ax[c].set_ylim(-70, 0)
        ax[c].grid(alpha=.3)
    ax[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(out / "02-band-envelopes-L-R.png", dpi=70)
    plt.close(fig)


def fig_tracks(seg, i_on, lp, out, plt):
    fig, ax = plt.subplots(1, 2, figsize=(15, 5.5))
    t = (np.arange(len(seg)) - i_on) / SR * 1000
    body = np.zeros(len(seg))
    body[i_on:] = L.render_body(lp["body"], len(seg) - i_on, SR)
    for m in lp["body"]["modes"]:
        z = F.heterodyne(seg, m["f"], SR)
        a = 20 * np.log10(2 * np.abs(z) + 1e-9)
        l, = ax[0].plot(t, a, lw=1, label=f"{m['f']:.0f} Hz")
        tm = np.arange(0, 120, 0.5)
        ax[0].plot(tm, m["db"] - 8.686 * (tm / m["tau_ms"]) ** m["shape"], "--", color=l.get_color(), lw=1)
    ax[0].set_xlim(-5, 120)
    ax[0].set_ylim(-80, -10)
    ax[0].set_title("body partials: heterodyne envelope (solid, 70 Hz bw) and fitted stretched exponential (dashed)")
    ax[0].legend(fontsize=7)
    ax[0].grid(alpha=.3)
    nodes = F.NODES
    sd = F.unit_noise_std(nodes)
    ref = F.band_env(seg, nodes, F.SMOOTH_MS) / sd[:, None]
    tot = F.band_env(synth_total(seg, i_on, lp), nodes, F.SMOOTH_MS) / sd[:, None]
    for k, f in enumerate(nodes):
        if f in (350, 1000, 2200, 4600, 9000):
            l, = ax[1].plot(t, 20 * np.log10(ref[k] + 1e-9), lw=1, label=f"{f} Hz node (ref)")
            ax[1].plot(t, 20 * np.log10(tot[k] + 1e-9), "--", color=l.get_color(), lw=1)
    ax[1].set_xlim(-5, 100)
    ax[1].set_ylim(-80, 10)
    ax[1].set_title("band tracks: reference (solid) vs click+noise+body synth (dashed), per-bin dB re white noise")
    ax[1].legend(fontsize=7)
    ax[1].grid(alpha=.3)
    fig.tight_layout()
    fig.savefig(out / "03-decay-tracks-and-fits.png", dpi=70)
    plt.close(fig)


def synth_total(seg, i_on, lp, names=("click", "noise", "body")):
    n = len(seg) - i_on
    mix, _ = L.render_hit({k: lp[k] for k in names}, n, SR)
    y = np.zeros(len(seg))
    y[i_on:] = mix
    return y


def fig_bass(ev, out, plt):
    fig, ax = plt.subplots(1, 3, figsize=(18, 5))
    h = ev["hits"]["track_start_s"]
    sub = ev["sub_per_hit"]
    ax[0].bar(range(len(h)), [s["f_hz"] for s in sub])
    ax[0].set_xticks(range(len(h)))
    ax[0].set_xticklabels([f"{v:.2f}" for v in h], rotation=45)
    ax[0].set_ylabel("Hz")
    ax[0].set_title("bass tone frequency under each click replay (t0)")
    clip = [r for r in ev["t1_copies"]]
    ax[1].scatter(range(len(clip)), [r["low_db"] for r in clip], label="below 150 Hz")
    ax[1].scatter(range(len(clip)), [r["high_db"] for r in clip], label="above 300 Hz (click)")
    ax[1].set_title("sabgm_t1: same click, 100 ms after each match (per match)")
    ax[1].set_ylabel("dB")
    ax[1].legend()
    ax[1].grid(alpha=.3)
    ax[2].plot([r["low_db"] for r in ev["lowband_vs_highband_t0"]], "o-", label="t0 below 150 Hz")
    ax[2].plot([r["high_db"] for r in ev["lowband_vs_highband_t0"]], "o-", label="t0 above 300 Hz")
    ax[2].set_title("t0 hits: low band follows the bass notes, click band the accent")
    ax[2].legend()
    ax[2].grid(alpha=.3)
    fig.tight_layout()
    fig.savefig(out / "04-bass-vs-percussion.png", dpi=70)
    plt.close(fig)


def fig_accent(ev, acc, out, plt):
    fig, ax = plt.subplots(1, 3, figsize=(18, 5))
    h = ev["hits"]["track_start_s"]
    for k, v in ev["gains"].items():
        ax[0].plot(h, v["gain_db"], "o-", label=k)
    ax[0].set_title("hit gain vs first hit per band (dB), right channel")
    ax[0].set_xlabel("track time s")
    ax[0].legend(fontsize=7)
    ax[0].grid(alpha=.3)
    ax[1].plot(h, ev["gains"]["700-1500"]["ncc"], "o-", label="700-1500")
    ax[1].plot(h, ev["gains"]["1500-4000"]["ncc"], "o-", label="1500-4000")
    ax[1].set_title("ncc against the first hit (9.2 s fits worst)")
    ax[1].legend()
    ax[1].grid(alpha=.3)
    for k, v in ev["decay_db_per_ms"].items():
        ax[2].plot(h, v, "o-", label=k)
    ax[2].set_title("decay rate dB/ms, 6-70 ms after hit start")
    ax[2].legend(fontsize=7)
    ax[2].grid(alpha=.3)
    fig.tight_layout()
    fig.savefig(out / "05-accent-per-hit.png", dpi=70)
    plt.close(fig)


def fig_synth(seg, i_on, lp, out, plt):
    fig, ax = plt.subplots(2, 3, figsize=(18, 8))
    names = ("click", "noise", "body", "sub")
    n = len(seg) - i_on
    ref = seg
    spec(ax[0, 0], ref, i_on / SR, 10000, 64, (-0.016, 0.15), -95, -40, "extracted first hit (mid)")
    y = np.zeros(len(seg))
    mix, parts = L.render_hit({k: lp[k] for k in names}, n, SR)
    y[i_on:] = mix
    spec(ax[0, 1], y, i_on / SR, 10000, 64, (-0.016, 0.15), -95, -40, "synthesized stack (all 4 layers)")
    for a, k in zip((ax[0, 2], ax[1, 0], ax[1, 1], ax[1, 2]), names):
        z = np.zeros(len(seg))
        z[i_on:] = parts[k]
        spec(a, z, i_on / SR, 10000 if k != "sub" else 600, 64 if k != "sub" else 441, (-0.016, 0.15), -95, -40, f"synthesized {k} layer")
    fig.tight_layout()
    fig.savefig(out / "06-layers-synth-vs-extracted.png", dpi=70)
    plt.close(fig)


def fig_opening(rdir, out, plt):
    from scipy.io import wavfile
    names = ["original", "g", "ghybrid", "m24-v1-click-body", "m24-v3-full-stack", "m24-v4-full-stack-accent"]
    fig, ax = plt.subplots(2, 3, figsize=(18, 8))
    for a, nm in zip(ax.flat, names):
        p = rdir / f"{nm}.wav"
        if not p.exists():
            continue
        sr, y = wavfile.read(p)
        y = y.astype(float) / 32768
        f, t, Z = stft(y, sr, nperseg=1024, noverlap=768)
        m = f <= 6000
        a.pcolormesh(t, f[m], 20 * np.log10(np.abs(Z[m]) + 1e-5), vmin=-110, vmax=-45, shading="auto")
        a.set_xlim(1.6, 2.7)
        a.set_title(nm, fontsize=9)
    fig.tight_layout()
    fig.savefig(out / "07-opening-1.6-2.7s-spectrograms.png", dpi=70)
    plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(paths.out_root() / "analysis" / "plots"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    plt = _plt()
    ev = json.loads((out.parent / "evidence.json").read_text())
    acc = L.load_params("accent")
    lp = {n: L.load_params(n) for n in L.LAYERS}
    x, _ = S.load()
    seg, i_on, t_on = F.reference()
    fig_anatomy(x, t_on, out, plt, ev["bands_hit1"])
    fig_tracks(seg, i_on, lp, out, plt)
    fig_bass(ev, out, plt)
    fig_accent(ev, acc, out, plt)
    fig_synth(seg, i_on, lp, out, plt)
    fig_opening(paths.out_root() / "renders", out, plt)
    print(sorted(p.name for p in out.glob("*.png")))


if __name__ == "__main__":
    main()
