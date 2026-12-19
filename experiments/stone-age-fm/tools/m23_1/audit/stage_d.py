"""Stage D: group-wise rollback (latest -> G) and ablation (G -> latest), per instrument and registry group,
with labelled opening renders. Distances are to G's stem (G is the user's preferred reference), plus the mix
score against the original clip. Nothing here is a listening verdict."""
import time
from .render_sets import *
from . import metrics as M
from .stage_d_lib import swap, inst_render, registry


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    S = lab("score")
    load_ref = lab("fit").load_ref
    specs, groups, comp_names = registry()
    ref = load_ref(CLIP); pr = presets()
    gs, gp, seed = g_stems(); ls = latest_stems(gs, pr, seed)
    N = len(ref); OPEN = int(9.7 * SR)

    def dist(a, b):
        n = min(len(a), len(b)); s = S.score(a[:n], b[:n], SR)
        return {k: s[k] for k in ("multiscale_spec", "onset", "decay_env", "harmonic_ratio", "perceptual")}

    def desc_gap(x, g):
        dx, dg = M.describe(x), M.describe(g)
        return {"lufs": dx["lufs"] - dg["lufs"], "centroid_ratio": dx["centroid_hz"] / dg["centroid_hz"], "crest_db": dx["crest_db"] - dg["crest_db"],
                "attack_ratio_db": dx["attack_ratio_db_median"] - dg["attack_ratio_db_median"], "decay20_s": dx["decay20_s_median"] - dg["decay20_s_median"]}

    gnames = sorted(groups) + ["gains"]
    rows = []; t0 = time.time()
    for inst in INSTS:
        if inst == "flute": continue    # flute params are frozen to F in both; nothing to roll back
        pres = [pr[n] for n, _ in USE[inst]]; gtgt = gs[inst]; d0 = dist(gtgt, ls[inst])
        rows.append({"inst": inst, "variant": "latest (no rollback)", "dir": "base", "dist": d0, "gap": desc_gap(ls[inst], gtgt)})
        for grp in gnames:
            if grp != "gains" and not any(n in p.values for p in pres for n in groups.get(grp, [])): continue
            # rollback: latest preset with group grp from G
            y = inst_render(inst, [swap(p, gp, inst, grp) for p in pres], rms(gtgt), seed)
            rows.append({"inst": inst, "variant": f"latest + G {grp}", "dir": "rollback", "group": grp, "dist": dist(gtgt, y), "gap": desc_gap(y, gtgt)})
            # ablation: G's own parameters with this group from latest (first preset), shows what the group alone costs
            yg = sum(w * stem(inst, swap(gp, p, inst, grp), seed) for (n, w), p in zip(USE[inst], pres))
            yg = yg * rms(gtgt) / rms(yg)
            rows.append({"inst": inst, "variant": f"G + latest {grp}", "dir": "ablate", "group": grp, "dist": dist(gtgt, yg), "gap": desc_gap(yg, gtgt)})
        # all groups rolled back (sanity: only the ones the preset carries) = G values, latest gains-structure
        print(inst, "done", round(time.time() - t0), flush=True)
    (OUT/"stage_d.json").write_text(json.dumps(rows, indent=1, default=float))
    for r in rows:
        if r["dir"] == "base": print(r["inst"], "BASE", {k: round(v, 2) for k, v in r["dist"].items()})
        else: print(" ", r["inst"], r["variant"], {k: round(v, 2) for k, v in r["dist"].items()})


if __name__ == "__main__":
    main()
