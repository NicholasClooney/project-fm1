"""Stage E: per-instrument descriptors, instrument-level swaps (scorer vs descriptors) and labelled opening renders."""
from .render_sets import *
from . import metrics as M
from . import stage_d_lib as D   # swap(), inst_render() shared with stage D


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    S = lab("score")
    fit = lab("fit"); load_ref, fmetric = fit.load_ref, fit.fmetric
    ref = load_ref(CLIP); pr = presets(); gs, gp, seed = g_stems(); ls = latest_stems(gs, pr, seed)
    N = len(ref); OPEN = int(9.7 * SR); res = {}

    # per-instrument descriptors G vs latest
    res["inst_desc"] = {i: {"G": M.describe(gs[i]), "latest": M.describe(ls[i])} for i in INSTS}

    def tab(x):
        full = S.score(ref[:len(x)], x[:N], SR); full["fmetric"] = fmetric(ref[:len(x)], x[:N])
        op = S.score(ref[:OPEN], x[:OPEN], SR); op["fmetric"] = fmetric(ref[:OPEN], x[:OPEN])
        return {"full": full, "opening": op}

    variants = {"G": dict(gs)}
    variants["latest"] = dict(ls)
    for i in INSTS:
        variants[f"latest with G {i}"] = {**ls, i: gs[i]}
        variants[f"G with latest {i}"] = {**gs, i: ls[i]}
    # top rollback groups per instrument (from stage D) applied to the latest ensemble
    TOP = {"woodblock": ["noise_bw", "tails", "room", "gains"], "drum": ["gains", "tails"], "bass": ["room", "gains", "tails"], "tone": ["room", "tails", "gains"]}
    for i, grps in TOP.items():
        pres = [pr[n] for n, _ in USE[i]]
        for g in grps:
            y = D.inst_render(i, [D.swap(p, gp, i, g) for p in pres], rms(gs[i]), seed)
            variants[f"latest with G {i}.{g}"] = {**ls, i: y}
    # cumulative: G's room on every latest instrument
    roomed = {}
    for i in INSTS:
        if i == "flute": roomed[i] = ls[i]; continue
        pres = [pr[n] for n, _ in USE[i]]
        roomed[i] = D.inst_render(i, [D.swap(p, gp, i, "room") for p in pres], rms(gs[i]), seed)
    variants["latest with G room (all)"] = roomed
    res["variants"] = {}
    mixes = {}
    for k, st in variants.items():
        m = mix(st)[:N]; mixes[k] = m
        t = tab(m); d = M.describe(m); d.pop("bands"); res["variants"][k] = {"scores": t, "lufs": d["lufs"], "crest_db": d["crest_db"], "centroid_hz": d["centroid_hz"], "onsets": d["onsets"], "peak": d["peak"]}
    (OUT/"stage_e.json").write_text(json.dumps(res, indent=1, default=float))

    # opening renders at the G opening LUFS, common safety gain keeps relative levels
    tgt = M.lufs(mixes["G"][:OPEN])
    outs = {"00-original-clip": (ref[:OPEN], "extracted")}
    for j, (k, m) in enumerate(mixes.items(), start=1):
        outs[f"{j:02d}-" + k.replace(" ", "-").replace(".", "_")] = (m[:OPEN], "synthesized")
    scaled = {k: (x * 10 ** ((tgt - M.lufs(x)) / 20), label) for k, (x, label) in outs.items()}
    k = min(1.0, .95 / max(np.abs(x).max() for x, _ in scaled.values()))
    lines = ["# Audit renders (opening 0-9.7 s, internal, not released for judging)", "",
             f"All files equal K-weighted loudness ({tgt * 1 + 10 * np.log10(k * k):.1f} LUFS after a common safety gain {20 * np.log10(k):+.1f} dB). Labels: extracted = original clip, synthesized = lab synth. Instruments: flute, bass, drum, woodblock, tone(pluck).", "",
             "| file | label | what | LUFS | crest dB | mix fmetric (opening) |", "|---|---|---|---|---|---|"]
    for name, (x, label) in scaled.items():
        write(OUT/"renders"/f"{name}.wav", x * k)
        key = [q for q in res["variants"] if name.endswith(q.replace(" ", "-").replace(".", "_"))]
        sc = res["variants"][key[0]]["scores"]["opening"]["fmetric"] if key else float("nan")
        lines.append(f"| renders/{name}.wav | {label} | {name.split('-', 1)[1].replace('-', ' ')} | {M.lufs(x * k):.1f} | {M.clip_stats(x * k)['crest_db']:.1f} | {sc:.3f} |")
    (OUT/"INDEX.md").write_text("\n".join(lines) + "\n")
    for k_, v in res["variants"].items():
        print(f"{k_:34s} full fmetric {v['scores']['full']['fmetric']:.3f} spec {v['scores']['full']['multiscale_spec']:.2f} perc {v['scores']['full']['perceptual']:.3f} | open fmetric {v['scores']['opening']['fmetric']:.3f} | lufs {v['lufs']:.1f} crest {v['crest_db']:.1f} cen {v['centroid_hz']:.0f} on {v['onsets']}")


if __name__ == "__main__":
    main()
