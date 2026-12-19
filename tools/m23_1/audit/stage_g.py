"""Stage G: mix-chain bias. G is one soft clip over the whole mix; the 'latest' ensemble sums separately
soft-clipped stems and then rescales. Does the chain alone change loudness, crest and score?"""
from .render_sets import *
from . import metrics as M


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    S = lab("score")
    fit = lab("fit"); load_ref, fmetric = fit.load_ref, fit.fmetric
    ref = load_ref(CLIP); pr = presets(); gs, gp, seed = g_stems(); ls = latest_stems(gs, pr, seed)
    K = 21855 / 32768
    def raw(y): return np.arctanh(np.clip(y / K, -.999, .999)) / 1.65     # undo Renderer.mix's tanh
    def joint(stems): return K * np.tanh(1.65 * sum(raw(v) for v in stems.values()))
    N = len(ref)
    Gfull = renderer().render(score(), gp, None, seed)[:N]
    rows = {}
    def row(name, x):
        d = M.describe(x); d.pop("bands")
        sc = S.score(ref[:len(x)], x[:N], SR); sc["fmetric"] = fmetric(ref[:len(x)], x[:N])
        rows[name] = {"lufs": d["lufs"], "rms_db": d["rms_db"], "crest_db": d["crest_db"], "peak": d["peak"], "centroid_hz": d["centroid_hz"], "scores": sc}
    row("ref", ref); row("G (R.render, joint soft clip)", Gfull); row("G stems summed (separate soft clips)", mix(gs)[:N])
    row("G joint rebuilt from stems", joint(gs)[:N])
    row("latest as marinas_latest (sum, RMS-matched to ref)", to_ref(mix(ls), ref))
    Lj = joint(ls)[:N]; row("latest with ONE joint soft clip (same stems)", Lj)
    Lj_g = Lj * rms(Gfull) / rms(Lj); row("latest joint, RMS-matched to G", Lj_g)
    write(OUT/"mixchain-latest-joint.wav", Lj_g * .8)
    (OUT/"stage_g.json").write_text(json.dumps(rows, indent=1, default=float))
    for k, v in rows.items(): print(f"{k:55s} lufs {v['lufs']:6.2f} rms {v['rms_db']:6.2f} crest {v['crest_db']:5.2f} pk {v['peak']:.2f} cen {v['centroid_hz']:.0f} fm {v['scores']['fmetric']:.3f} spec {v['scores']['multiscale_spec']:.2f}")


if __name__ == "__main__":
    main()
