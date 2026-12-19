"""Stage F: where in frequency does the fit loss (fmetric) come from? Bin-count weighting bias."""
from scipy import signal
from .render_sets import *
from . import metrics as M


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fit = lab("fit"); load_ref, fmetric = fit.load_ref, fit.fmetric
    _spectrum, _floor, SIZES = fit._spectrum, fit._floor, fit.SIZES
    ref = load_ref(CLIP); pr = presets(); gs, gp, seed = g_stems(); ls = latest_stems(gs, pr, seed)
    G = mix(gs)[:len(ref)]; L = to_ref(mix(ls), ref)
    EDGES = [(0, 150), (150, 500), (500, 2000), (2000, 5000), (5000, 9000)]

    def share(x, y, n):
        a, b, f = _spectrum(x, n), _spectrum(y, n), _floor(n)
        e = ((np.log1p(abs(a) / f) - np.log1p(abs(b) / f)) ** 2).mean(0)          # per bin
        freqs = np.arange(1, 1 + len(e)) * SR / n
        out = {}
        for lo, hi in EDGES:
            m = (freqs >= lo) & (freqs < hi); out[f"{lo}-{hi}"] = {"bins_frac": float(m.mean()), "loss_share": float(e[m].sum() / e.sum()), "mean_sq_err": float(e[m].mean())}
        return out
    res = {}
    for n in SIZES:
        res[f"n{n}"] = {"G": share(ref, G[:len(ref)], n), "latest": share(ref, L[:len(ref)], n)}
    # how much do level errors change the loss: per-band gain +3 dB on G
    def band_gain(x, lo, hi, g):
        sos = signal.butter(4, [max(lo, 20), hi], "bp", fs=SR, output="sos")
        return x + (10 ** (g / 20) - 1) * signal.sosfilt(sos, x)
    base = fmetric(ref, G)
    res["band_gain_plus6db_on_G"] = {f"{lo}-{hi}": fmetric(ref, band_gain(G, lo, hi, 6)) - base for lo, hi in EDGES}
    res["band_gain_minus6db_on_G"] = {f"{lo}-{hi}": fmetric(ref, band_gain(G, lo, hi, -6)) - base for lo, hi in EDGES}
    res["base_fmetric_G"] = base
    (OUT/"stage_f.json").write_text(json.dumps(res, indent=1))
    for k, v in res.items():
        print(k, json.dumps(v if not isinstance(v, dict) or "G" not in v else {t: {b: round(d["loss_share"], 3) for b, d in bb.items()} | {"bins": {b: round(d["bins_frac"], 3) for b, d in bb.items()}} for t, bb in v.items()}, default=float)[:700])


if __name__ == "__main__":
    main()
