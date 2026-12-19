"""Raw vs cleaned transcription against the V7 MIDI on the t0 window: matched, extra, missing.

Usage (from experiments/stone-age-fm-mk2/): uv run python tools/compare_v7.py [--sweep]
Writes scratch/cleanup-vs-v7.md. Onset match within 80 ms (greedy one-to-one), with and without
the same exact pitch. Estimate = "other" stem notes (all, or only midi >= 66 for Air) shifted onto
the V7 clock; reference = V7 Air (+ Dry). --sweep lists min_vel values for the threshold.
"""
import argparse
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cleanup_notes as cn  # noqa: E402
import crosscheck as cc  # noqa: E402

TOL = 0.08


def stats(est, ref, tol=TOL):
    out = {}
    for name, same in (("onset", lambda e, r: True), ("exact", lambda e, r: e["midi"] == r["midi"])):
        tp = cc.match_count(est, ref, tol, same)
        out[name] = dict(matched=tp, extra=len(est) - tp, missing=len(ref) - tp)
    return out


def window_notes(notes):
    shifted = [dict(n, start_s=n["start_s"] - cc.WIN_START) for n in notes]
    return cc.in_window(shifted, 0.0, cc.WIN_LEN)


def compare(raw, cleaned, v7, tol=TOL):
    """Rows (label, est, ref) -> stats; all inputs already on the V7 window clock."""
    air = lambda ns: [n for n in ns if n["midi"] >= cc.SPLIT]
    sets = [("Air (>=66) vs V7 Air", air, v7["air"]), ("all other vs V7 Air+Dry", lambda ns: ns, v7["air"] + v7["dry"])]
    rows = []
    for label, pick, ref in sets:
        for kind, notes in (("raw", raw), ("cleaned", cleaned)):
            est = pick(notes)
            rows.append(dict(pair=label, kind=kind, est=len(est), ref=len(ref), **stats(est, ref, tol)))
    return rows


def markdown(rows):
    out = ["| pair | notes | est | ref | onset matched | extra | missing | exact matched | extra | missing |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        o, e = r["onset"], r["exact"]
        out.append(f"| {r['pair']} | {r['kind']} | {r['est']} | {r['ref']} | {o['matched']} | {o['extra']} | {o['missing']} | "
                   f"{e['matched']} | {e['extra']} | {e['missing']} |")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sweep", action="store_true")
    a = ap.parse_args()
    p = cn.Params()
    index = cn.json.loads((cn.STEMS / "index.json").read_text())
    folder = cn.STEMS / index["sabgm_t0"]
    v7 = {k: cc.in_window(v, 0.0, cc.WIN_LEN) for k, v in cc.load_v7().items()}
    raw = window_notes(cn.raw_notes(folder, "other"))
    cleaned = window_notes(cn.load_cleaned("sabgm_t0", "other", p, index=index))
    md = ""
    for tol in (0.05, 0.08):
        md += "## t0 window, %d ms, min_vel %d\n\n" % (tol * 1000, p.min_vel) + markdown(compare(raw, cleaned, v7, tol)) + "\n\n"
    if a.sweep:
        md += "\n## min_vel sweep (all other vs V7 Air+Dry, onset)\n\n| min_vel | est | matched | extra | missing | F1 |\n|---|---|---|---|---|---|\n"
        ref = v7["air"] + v7["dry"]
        for mv in (0, 10, 20, 30, 40, 50, 60, 70):
            ns = window_notes(cn.load_cleaned("sabgm_t0", "other", replace(p, min_vel=mv), index=index))
            s = stats(ns, ref)["onset"]
            pr, rc, f1 = cc.prf(s["matched"], len(ns), len(ref))
            md += f"| {mv} | {len(ns)} | {s['matched']} | {s['extra']} | {s['missing']} | {f1:.2f} |\n"
    cc.HERE.joinpath("scratch", "cleanup-vs-v7.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
