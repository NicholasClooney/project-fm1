"""Stage A+B: param diff G vs latest, and descriptor/score comparison of the pair the user heard."""
from .render_sets import *
from . import metrics as M


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    load_ref = lab("fit").load_ref
    evaluate = lab("g_run").evaluate
    REGISTRY = lab("registry").REGISTRY
    TimbreParams = lab("params").TimbreParams
    ref = load_ref(CLIP); specs = REGISTRY.specs(); pr = presets(); gp, seed = g_params()
    res = {}

    # ---- A: parameter diff (normalised by registry range)
    def nd(n, a, b):
        s = specs[n]; return (a - b) / (s.hi - s.lo)
    inst_of = {n: i.name for i in REGISTRY.instruments.values() for c in i.components for n in c.uses}
    rows = []
    for inst, uses in USE.items():
        for pname, w in uses:
            p = pr[pname]
            for n, v in sorted(p.values.items()):
                gv = gp.values.get(n, specs[n].default)
                rows.append({"inst": inst, "preset": pname, "param": n, "group": specs[n].group, "latest": v, "G": gv,
                             "norm_diff": nd(n, v, gv), "latest_at_bound": bool(abs(v - specs[n].lo) < .01 * (specs[n].hi - specs[n].lo) or abs(v - specs[n].hi) < .01 * (specs[n].hi - specs[n].lo))})
    grow = []
    for inst, uses in USE.items():
        for pname, w in uses:
            comps = [c.name for i in REGISTRY.instruments.values() if i.name == inst for c in i.components if c.tail_tau]
            for c in comps:
                for k in (c + "_attack", c + "_tail"):
                    grow.append({"inst": inst, "preset": pname, "gain": k, "latest": pr[pname].gains.get(k, 1), "G": gp.gains.get(k, 1)})
    # night marinas job best (final-paused vs 0614) vs G
    def job_best(p):
        c = json.loads(p.read_text())["state"]["candidates"][0]; return TimbreParams(c["values"], c["gains"]), c["loss"]
    jf, lf = job_best(JOB_FINAL); j6, l6 = job_best(JOB_0614)
    jrows = []
    for n in sorted(specs):
        if not specs[n].free: continue
        jrows.append({"param": n, "group": specs[n].group, "G": gp.values.get(n, specs[n].default), "job_0614": j6.values.get(n, specs[n].default),
                      "job_final": jf.values.get(n, specs[n].default), "norm_G_vs_final": nd(n, gp.values.get(n, specs[n].default), jf.values.get(n, specs[n].default))})
    jg = [{"gain": k, "G": gp.gains.get(k), "job_0614": j6.gains.get(k), "job_final": jf.gains.get(k)} for k in sorted(gp.gains)]
    res["param_rows"] = rows; res["gain_rows"] = grow; res["job_rows"] = jrows; res["job_gain_rows"] = jg
    res["job_loss"] = {"final": lf, "0614": l6}

    # ---- B: the pair the user heard + equal-loudness re-evaluation
    pair = {"ref": ref, "G": load_ref(IN/"ref/marinas-G-20s-decoded.wav"), "latest": load_ref(IN/"ref/marinas-latest-20s-decoded.wav")}
    n = min(map(len, pair.values())); pair = {k: v[:n] for k, v in pair.items()}
    res["pair_describe"] = {k: M.describe(v) for k, v in pair.items()}
    def lufs_match(x, target): return x * 10 ** ((target - M.lufs(x)) / 20)
    tgt = M.lufs(pair["ref"])
    res["pair_scores_asheard"] = {k: evaluate(pair["ref"], v) for k, v in pair.items() if k != "ref"}
    eq = {k: lufs_match(v, tgt) for k, v in pair.items() if k != "ref"}
    res["pair_scores_lufs_matched"] = {k: evaluate(pair["ref"], v) for k, v in eq.items()}
    # the lab scores the render, not the m4a, but levels differ: the lab scored the raw wav (rms-matched to ref for latest)
    (OUT/"stage_ab.json").write_text(json.dumps(res, indent=1, default=float))
    for k, v in res["pair_describe"].items(): print(k, round(v["lufs"], 2), round(v["a_loud_db"], 2), round(v["crest_db"], 2), round(v["centroid_hz"]))
    for tag in ("pair_scores_asheard", "pair_scores_lufs_matched"):
        print(tag)
        for k, v in res[tag].items():
            for seg, d in v.items(): print(" ", k, seg, {a: round(b, 3) for a, b in d.items()})


if __name__ == "__main__":
    main()
