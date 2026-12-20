"""Short search with the calibrated scorer (scratch/calibrate/fit.json), in three stages.

    uv run python tools/calibrated_search.py shortlist   # rescore every cached axes evaluation, mutate the best, render the shortlist
    HF_HUB_OFFLINE=1 scratch/tools/embed-venv/bin/python tools/calibrated_search.py rerank   # add the MERT L8 term, pick the top
    uv run python tools/calibrated_search.py render      # full t0-window stereo wavs of the top picks

Total = sum(weight * raw axis score) + weight * MERT L8 frame distance of the pairwise 3 s excerpt to the original excerpt.
Scores rank candidates; they are not quality.
"""
import json
import sys
import wave
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

CAL = Path("scratch/calibrate")
CANDS = CAL / "cands"
SHORT, MUT_PARENTS, MUT_EACH, TOP, WORKERS = 160, 40, 5, 6, 8


def weights():
    rep = json.loads((CAL / "fit.json").read_text())
    return rep["sets"][rep["best"]]["weights_per_raw_unit"]


def axes_part(scores, w):
    return sum(w.get(a, 0.0) * scores[a] for a in ("notes", "timbre", "space", "level"))


def render_one(item):
    """Worker: params -> (key, 3 s excerpt written, scores of the render)."""
    from axes import params as pm, search as se
    from axes import scores as sc
    from tools.build_pairwise_pool import excerpt, write
    if "ctx" not in se._state:
        se._state["ctx"] = se.load_context()
    r, t, notes = se._state["ctx"]
    key, p = item
    x = pm.heard(r, p, notes)
    s, _ = sc.score_all(t, x)
    CANDS.mkdir(parents=True, exist_ok=True)
    write(CANDS / f"{key}.wav", excerpt(x.T))
    return key, {k: float(v) for k, v in s.items()}


def shortlist():
    from axes import params as pm, search as se
    w = weights()
    rows = {}
    for f in [*Path("scratch/axes").glob("axes*.jsonl"), Path("scratch/axes/stage2.jsonl")]:
        for r in se.usable(se.load_cache(f).values()):
            rows[r["key"]] = r
    rank = sorted(rows.values(), key=lambda r: axes_part(r["scores"], w))
    print(f"{len(rows)} cached evaluations; best axes-part {axes_part(rank[0]['scores'], w):.3f}", flush=True)
    rng = np.random.default_rng(39)
    with ProcessPoolExecutor(WORKERS) as ex:
        mut = [pm.mutate(r["params"], rng, 0.05) for r in rank[:MUT_PARENTS] for _ in range(MUT_EACH)]
        new = list(ex.map(se.evaluate, mut, chunksize=4))
        for r in se.usable(new):
            rows[r["key"]] = r
        rank = sorted(rows.values(), key=lambda r: axes_part(r["scores"], w))
        pick = rank[:SHORT - 40] + [rank[i] for i in rng.choice(np.arange(SHORT, 1500), 40, replace=False)]
        items = [(r["key"], r["params"]) for r in pick]
        done = dict(ex.map(render_one, items, chunksize=2))
    out = [{"key": k, "params": rows[k]["params"], "scores": done[k]} for k in done]
    (CAL / "shortlist.json").write_text(json.dumps(out))
    print(f"{len(out)} rendered", flush=True)


def rerank():
    import soundfile as sf
    from embed import metrics
    from embed.extract import mert_embedder
    w = weights()
    items = json.loads((CAL / "shortlist.json").read_text())
    mert = mert_embedder()
    om = mert(Path("scratch/pairwise/original.wav")).astype(np.float32)[8]
    for it in items:
        m = mert(CANDS / f"{it['key']}.wav").astype(np.float32)[8]
        it["mert8"] = metrics.frame_cosine_distance(m, om)
        it["total"] = axes_part(it["scores"], w) + w.get("mert8", 0.0) * it["mert8"]
    items.sort(key=lambda r: r["total"])
    (CAL / "ranked.json").write_text(json.dumps(items))
    for it in items[:12]:
        print(it["key"], round(it["total"], 3), round(it["mert8"], 4), {k: round(v, 2) for k, v in it["scores"].items()})


def render():
    from axes import params as pm, search as se
    from scipy.io import wavfile
    items = json.loads((CAL / "ranked.json").read_text())
    r, _, notes = se.load_context()
    out = CAL / "listen"
    out.mkdir(exist_ok=True)
    for it in items[:TOP]:
        x = pm.heard(r, it["params"], notes)
        pcm = np.clip(np.round(x.T * 32767), -32768, 32767).astype("<i2")
        wavfile.write(out / f"{it['key']}.wav", 22050, pcm)
        print(it["key"], flush=True)


if __name__ == "__main__":
    {"shortlist": shortlist, "rerank": rerank, "render": render}[sys.argv[1]]()
