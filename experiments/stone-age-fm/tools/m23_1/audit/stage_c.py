"""Stage C: does the scorer agree with the verdict, per instrument and at the mix, and what is it blind to?"""
from scipy import signal
from .render_sets import *
from .stems import aligned, MAP
from . import metrics as M


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    S = lab("score")
    fit = lab("fit"); load_ref, fmetric = fit.load_ref, fit.fmetric
    evaluate = lab("g_run").evaluate
    ref = load_ref(CLIP); pr = presets()
    gs, gp, seed = g_stems(); ls = latest_stems(gs, pr, seed)
    Gfull = renderer().render(score(), gp, None, seed)[:len(ref)]
    res = {}

    def table(x):
        d = evaluate(ref, x)
        full = S.score(ref[:len(x)], x[:len(ref)], SR)
        full["fmetric"] = fmetric(ref[:len(x)], x[:len(ref)])
        op = slice(0, int(9.7 * SR)); o = S.score(ref[op], x[op], SR); o["fmetric"] = fmetric(ref[op], x[op])
        return {"full": full, "opening_0_9.7s": o, "train_b01": d["train_b01"], "heldout_b3_7": d["heldout_b3_7"]}

    # --- per-instrument proxy check against Demucs stems
    dem, off, corr = aligned(ref); n = len(ref)
    groups = {"bass": ["bass"], "drums(drum+woodblock)": ["drum", "woodblock"], "pluck+flute(tone+flute)": ["tone", "flute"], "tone only": ["tone"]}
    dmap = {"bass": dem["bass"], "drums(drum+woodblock)": dem["drums"], "pluck+flute(tone+flute)": dem["other"], "tone only": dem["other"]}
    stemres = {}
    for g, insts in groups.items():
        d = dmap[g][:n]; out = {}
        for tag, st in (("G", gs), ("latest", ls)):
            x = sum(st[i] for i in insts)[:n]
            sc = S.score(d, x, SR); sc["fmetric"] = fmetric(d, x); sc["level_db"] = db(rms(x)) - db(rms(d)); sc["lufs"] = M.lufs(x)
            out[tag] = sc
        out["demucs_lufs"] = M.lufs(d); stemres[g] = out
    res["stem_proxy"] = stemres; res["stem_align"] = {"offset_s": off, "corr_sum_vs_clip": corr}

    # --- mix-level table
    res["mix"] = {"G": table(Gfull)}
    Lm = to_ref(mix(ls), ref); res["mix"]["latest(rms-matched to ref, as marinas_latest)"] = table(Lm)
    Lg = Lm * 10 ** ((M.lufs(Gfull) - M.lufs(Lm)) / 20); res["mix"]["latest(LUFS-matched to G)"] = table(Lg)
    Gl = Gfull * 10 ** ((M.lufs(Lm) - M.lufs(Gfull)) / 20); res["mix"]["G(LUFS-matched to latest)"] = table(Gl)

    # --- gain sweep (is the scorer level-sensitive, and which way does it lean?)
    sweep = {}
    for g in (-12, -6, -3, 0, 3, 6, 12):
        sweep[g] = {"G": table(Gfull * 10 ** (g / 20))["full"], "latest": table(Lm * 10 ** (g / 20))["full"]}
    res["gain_sweep"] = sweep

    # --- perturbations of the G mix that an ear notices at once
    base = mix(gs)[:len(ref)]
    def shift(x, ms): k = int(ms / 1000 * SR); return np.concatenate([np.zeros(k), x])[:len(x)] if k >= 0 else np.concatenate([x[-k:], np.zeros(-k)])
    def smear(x, ms): k = max(2, int(ms / 1000 * SR)); w = np.hanning(k); return signal.fftconvolve(x, w / w.sum())[:len(x)]
    pert = {"G (sum of stems, baseline)": base}
    for i in INSTS: pert[f"mute {i}"] = base - gs[i][:len(ref)]
    pert["drum+woodblock +10ms"] = base - gs["drum"][:len(ref)] - gs["woodblock"][:len(ref)] + shift(gs["drum"][:len(ref)] + gs["woodblock"][:len(ref)], 10)
    pert["drum+woodblock +30ms"] = base - gs["drum"][:len(ref)] - gs["woodblock"][:len(ref)] + shift(gs["drum"][:len(ref)] + gs["woodblock"][:len(ref)], 30)
    pert["all transients smeared 6 ms"] = smear(base, 6)
    pert["all transients smeared 12 ms"] = smear(base, 12)
    pert["drums -12 dB"] = base - .75 * (gs["drum"][:len(ref)] + gs["woodblock"][:len(ref)])
    pert["bass -12 dB"] = base - .75 * gs["bass"][:len(ref)]
    pert["tone -12 dB"] = base - .75 * gs["tone"][:len(ref)]
    pert["soft clip x2 drive"] = np.tanh(2 * base) / 2
    pert["hard sub cut <120 Hz"] = signal.sosfilt(signal.butter(4, 120, "hp", fs=SR, output="sos"), base)
    pert["lowpass 4 kHz"] = signal.sosfilt(signal.butter(4, 4000, "lp", fs=SR, output="sos"), base)
    prt = {}
    for k, x in pert.items():
        t = table(x)["full"]; t["lufs"] = M.lufs(x); prt[k] = t
    res["perturb"] = prt
    (OUT/"stage_c.json").write_text(json.dumps(res, indent=1, default=float))
    for g, o in stemres.items(): print(g, "G", {a: round(b, 3) for a, b in o["G"].items()}, "\n   latest", {a: round(b, 3) for a, b in o["latest"].items()})
    for k, v in res["mix"].items(): print(k, {a: round(b, 3) for a, b in v["full"].items()})
    for k, v in prt.items(): print(k, {a: round(b, 2) for a, b in v.items()})


if __name__ == "__main__":
    main()
