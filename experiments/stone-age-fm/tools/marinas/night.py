"""Unattended overnight driver: excerpts -> autoscore -> optimisation rounds -> held-out -> clustering ->
renders -> blind A/B -> LISTEN.md. Everything checkpoints under --out; rerunning resumes.

    python -m tools.marinas.night run --out ../../scratch/marinas-lab/night --until 07:30
    python -m tools.marinas.night status --out ../../scratch/marinas-lab/night
    tools/marinas/night.sh <same args>      # restart-on-crash wrapper (launch with nohup caffeinate)

Per-job and per-step failures are logged and skipped, never fatal. Scores are multi-dimensional.
Marinas (sabgm_t0 clip, F's 8-bar arrangement) gets most of the time; the other tracks feed shared
class presets via MultiInner over several excerpts, with held-out excerpts kept aside.
"""
from __future__ import annotations
import argparse, datetime as dt, json, time, traceback, zlib
from pathlib import Path
import numpy as np
from scipy.io import wavfile

TRACKS = ("sabgm_t0", "sabgm_t1", "sabgm_f0", "sabgm_f1", "sabgm_d0", "sabgm_d1", "sabgm_d2", "sabgm_b0", "sabgm_b1", "sabgm_s1")
def _root():
    """Directory holding the ignored scratch/ data (the main checkout; worktrees do not have it)."""
    for d in (Path.cwd(), *Path.cwd().parents):
        if (d / "scratch/marinas-lab/f-baseline").exists():
            return d
    return Path.cwd()


ROOT = _root()
STEMS = ROOT / "scratch/stems"
CLIP = ROOT / "scratch/marinas-lab/f-baseline/reference/clip.wav"
F_WAV = ROOT / "scratch/marinas-lab/f-baseline/examples/Marinas-F.wav"
SR = 44100
TOP_K = 5
MAX_FAILS = 3


class Night:
    def __init__(self, out, until: dt.datetime, smoke=False, tracks=TRACKS, seed=98, reserve_min=25):
        self.out = Path(out); self.out.mkdir(parents=True, exist_ok=True)
        self.until, self.smoke, self.tracks, self.seed = until, smoke, tuple(tracks), seed
        self.reserve = dt.timedelta(minutes=reserve_min if not smoke else 0)
        self.jobs_dir = self.out / "jobs"; self.jobs_dir.mkdir(exist_ok=True)
        self.inners: dict = {}

    # ---- plumbing
    def log(self, msg, summary=False):
        line = f"{dt.datetime.now():%H:%M:%S} {msg}"
        with open(self.out / "night.log", "a") as f:
            f.write(line + "\n")
        if summary:
            print(line, flush=True)

    def jpath(self, jid): return self.jobs_dir / f"{jid}.json"

    def jload(self, jid):
        p = self.jpath(jid)
        return json.loads(p.read_text()) if p.exists() else None

    def jsave(self, jid, rec):
        p = self.jpath(jid); tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(rec, default=float)); tmp.replace(p)

    def step(self, name, fn):
        """Run a finalize step once; failures are logged and the step is retried on the next restart."""
        mark = self.out / f"step-{name}.done"
        if mark.exists():
            return
        t0 = time.time()
        try:
            fn(); mark.write_text(f"{time.time() - t0:.1f}s")
            self.log(f"step {name} ok {time.time() - t0:.0f}s", True)
        except Exception:
            self.log(f"step {name} FAILED\n{traceback.format_exc()}", True)
            (self.out / "failures.log").open("a").write(f"step {name}\n{traceback.format_exc()}\n")

    # ---- stage 1-2: excerpts and auto scores
    def prepare(self):
        from . import excerpts
        from .audio_io import load_mono
        from .autoscore import autoscore
        cat = excerpts.build_catalog(STEMS, self.out / "excerpts.json", list(self.tracks),
                                     per_class=3 if self.smoke else 8)
        self.catalog = cat
        self.classes = {}
        for cls, exs in cat["classes"].items():
            items = []
            for k, e in enumerate(exs):
                x, sr = load_mono(Path(STEMS) / e["track"] / f"{e['stem']}.wav", SR)
                a = int(e["t0"] * SR); seg = x[a:a + int(e["dur"] * SR)].astype(float)
                if len(seg) < SR:
                    continue
                items.append({"id": f"{e['track']}@{e['t0']:.0f}", "ref": seg, "excerpt": e,
                              "score": autoscore(seg, SR, cls)})
            items = [i for i in items if len(i["score"].notes) >= 2]
            if len(items) >= 2:
                self.classes[cls] = {"held": items[-1:], "train": items[:-1]} if len(items) > 2 else {"held": [], "train": items}
        self.log(f"prepared {len(self.classes)} classes: " + ", ".join(f"{c}({len(v['train'])}+{len(v['held'])})" for c, v in self.classes.items()), True)

    # ---- optimisation jobs
    def job_ids(self):
        return ["marinas"] + [f"class-{c}" for c in self.classes]

    def inner(self, jid):
        if jid in self.inners:
            return self.inners[jid][0]
        from .fit import InnerFit, MultiInner, load_ref
        from .marinas_score import marinas_score
        from .registry import REGISTRY, ROOM_NAMES
        if jid == "marinas":
            ref = load_ref(CLIP)
            inner = InnerFit(ref, marinas_score(), start_bar=0, bars=2, seed=self.seed)
            specs = REGISTRY.specs()
            names = sorted(n for n, s in specs.items() if s.free and not n.startswith("flute."))   # marinas keeps F's flute
        else:
            cls = jid[6:]
            from .autoscore import CLASS_INSTRUMENT
            inst = REGISTRY.instruments[CLASS_INSTRUMENT[cls]]
            inner = MultiInner([InnerFit(i["ref"], i["score"], span=(0, len(i["ref"])), seed=self.seed) for i in self.classes[cls]["train"]])
            specs = REGISTRY.specs()
            names = sorted({n for c in inst.components for n in c.all_uses if n in specs and specs[n].free})
        self.inners[jid] = (inner, names)
        return inner

    def round(self, jid, budget):
        from .fit import fit_round
        from .params import TimbreParams
        rec = self.jload(jid) or {"state": None, "fails": 0, "seconds": 0.0, "rounds": 0}
        if rec["fails"] >= MAX_FAILS:
            return
        t0 = time.time()
        try:
            inner = self.inner(jid); names = self.inners[jid][1]
            if not names:
                if not rec["state"]:  # no free params: record the fixed preset's loss once
                    pg, loss, _ = inner.fit(TimbreParams())
                    rec["state"] = {"round": 1, "candidates": [{"values": pg.values, "gains": pg.gains, "loss": loss}],
                                    "log": [{"candidates": 1, "best": loss}]}
                    rec["rounds"] = 1
                rec["fails"] = MAX_FAILS; rec["error"] = "no free params (fixed preset)"
            else:
                seed = self.seed + zlib.crc32(jid.encode()) % 10000
                rec["state"] = fit_round(rec["state"], inner, seed, budget_s=budget, names=names, top_k=TOP_K)
                rec["rounds"] = rec["state"]["round"]; rec["fails"] = 0
        except Exception:
            rec["fails"] += 1; rec["error"] = traceback.format_exc()[-800:]
            self.log(f"{jid} round FAILED ({rec['fails']}): {rec['error'][-200:]}")
            (self.out / "failures.log").open("a").write(f"{jid}\n{traceback.format_exc()}\n")
        rec["seconds"] += time.time() - t0
        self.jsave(jid, rec)
        st = rec.get("state")
        if st:
            self.log(f"{jid} round {st['round']} best {st['candidates'][0]['loss']:.4f} cands {st['log'][-1]['candidates']}", True)

    def optimise(self):
        ids = self.job_ids()
        weights = {j: (3 if j == "marinas" else 1) for j in ids}
        bud = 4 if self.smoke else 150
        while dt.datetime.now() < self.until - self.reserve:
            live = []
            for j in ids:
                r = self.jload(j) or {"rounds": 0, "fails": 0}
                if r["fails"] < MAX_FAILS:
                    live.append((r["rounds"] / weights[j], j))
            if not live:
                break
            live.sort()
            self.round(live[0][1], bud if live[0][1] != "marinas" else bud * 2)
            if self.smoke and all((self.jload(j) or {"rounds": 0, "fails": 0})["rounds"] >= 1 or (self.jload(j) or {"fails": 0})["fails"] >= MAX_FAILS for j in ids):
                break

    # ---- finalize
    def write_wav(self, rel, x):
        p = self.out / rel; p.parent.mkdir(parents=True, exist_ok=True)
        x = np.asarray(x, float); pk = np.abs(x).max()
        wavfile.write(p, SR, (x / pk * 0.9 if pk > 0 else x).astype(np.float32))
        return p

    def best_params(self, jid, k=0):
        from .params import TimbreParams
        c = self.jload(jid)["state"]["candidates"][k]
        return TimbreParams(c["values"], c["gains"]), c["loss"]

    def finalize_marinas(self):
        from . import score as S
        from .fit import load_ref, seg_samples
        from .marinas_score import marinas_score
        from .render import Renderer
        ref = load_ref(CLIP); r = Renderer()
        cands = {}
        f = load_ref(F_WAV); cands["F"] = f
        rec = self.jload("marinas")
        for k in range(min(3, len(rec["state"]["candidates"]))):
            p, loss = self.best_params("marinas", k)
            y = r.render(marinas_score(), p, None, self.seed)
            cands[f"G{k+1}"] = y
            self.write_wav(f"renders/marinas-G{k+1}.wav", y)
            (self.out / "renders" / f"marinas-G{k+1}.params.json").write_text(json.dumps(
                {"values": p.values, "gains": p.gains, "train_loss": loss, "seed": self.seed}))
        spans = {"train(bars1-2)": seg_samples(0, 2), "heldout(bar3)": seg_samples(2, 1), "bars4+": seg_samples(3, 3)}
        table = {}
        for name, y in cands.items():
            n = min(len(y), len(ref))
            table[name] = {sn: S.score(ref[a:min(b, n)], y[a:min(b, n)], SR) for sn, (a, b) in spans.items()}
        (self.out / "marinas-scores.json").write_text(json.dumps(table, indent=1, default=float))
        from . import blindab
        trials = [{"name": sn, "reference": ref[a:b], "candidates": {k: v[a:min(b, len(v))] for k, v in cands.items()}}
                  for sn, (a, b) in spans.items()]
        blindab.build_set(self.out / "ab" / "marinas", trials, sr=SR, seed=self.seed, title="Marinas: F vs G candidates (blind)")
        self.marinas_cands = list(cands)

    def finalize_classes(self):
        from .autoscore import CLASS_INSTRUMENT
        from .cluster import cluster_presets
        from .events import Note, Score
        from .fit import InnerFit
        from .registry import REGISTRY
        from .render import Renderer
        from . import score as S
        r = Renderer(); specs = REGISTRY.specs(); lib = {}
        for cls, d in self.classes.items():
            rec = self.jload(f"class-{cls}")
            if not rec or not rec.get("state"):
                lib[cls] = {"status": "no result", "error": (rec or {}).get("error")}; continue
            names = self.inners[f"class-{cls}"][1] if f"class-{cls}" in self.inners else None
            cs = rec["state"]["candidates"]
            names = names or sorted(cs[0]["values"])
            bounds = {n: (specs[n].lo, specs[n].hi) for n in names if n in specs}
            pres = [{n: c["values"].get(n, specs[n].default) for n in bounds} for c in cs]
            cl = cluster_presets(pres, bounds, k=min(3, len(cs))) if len(cs) > 1 else {"labels": [0], "sizes": [1]}
            reps = {}
            for lab, c in zip(cl["labels"], cs):
                reps.setdefault(lab, c)
            presets = []
            inst = CLASS_INSTRUMENT[cls]
            items = sorted(reps.items())
            if inst == "flute":
                items = [("flute-F", self.flute_f_candidate(cls))] + items
            for li, c in items:
                from .params import TimbreParams
                p = TimbreParams(c["values"], c["gains"]); name = f"{cls}-{li}" if li == "flute-F" else f"{cls}-c{li}"
                held = []
                for it in d["held"]:
                    try:
                        inn = InnerFit(it["ref"], it["score"], span=(0, len(it["ref"])), seed=self.seed)
                        hp, hl, _ = inn.fit(p)
                        held.append({"excerpt": it["id"], "loss": hl, "scores": S.score(it["ref"][:int(it["score"].length * SR)],
                                      r.render(it["score"], hp, None, self.seed)[:len(it["ref"])], SR)})
                    except Exception:
                        self.log(f"heldout {name} failed: {traceback.format_exc()[-200:]}")
                demo = self.demo(r, inst, p, d, name)
                presets.append({"name": name, "train_loss": c["loss"], "values": c["values"], "gains": c["gains"],
                                "heldout": held, "demo": demo})
            lib[cls] = {"status": "ok", "instrument": inst, "rounds": rec["rounds"], "seconds": rec["seconds"],
                        "clusters": cl.get("sizes"), "presets": presets,
                        "train_excerpts": [i["id"] for i in d["train"]], "heldout_excerpts": [i["id"] for i in d["held"]]}
        (self.out / "library.json").write_text(json.dumps(lib, indent=1, default=float))
        self.lib = lib

    def flute_f_candidate(self, cls):
        """F's fixed flute as a candidate: loss and gains from the pre-unfreeze checkpoint when kept, else refitted."""
        from .params import TimbreParams
        from .registry import REGISTRY
        vals = dict(REGISTRY.instruments["flute"].presets["flute-F"])
        old = self.out / "flute-F" / f"class-{cls}.json"
        if old.exists():
            c = json.loads(old.read_text())["state"]["candidates"][0]
            return {"values": vals, "gains": c["gains"], "loss": c["loss"]}
        inner = self.inner(f"class-{cls}")
        pg, loss, _ = inner.fit(TimbreParams(vals))
        return {"values": vals, "gains": pg.gains, "loss": loss}

    def flute_ab(self):
        """Blind A/B: flute-F vs the optimised flute (best non-baseline preset) on the flute excerpts and Marinas."""
        from . import blindab
        from .params import TimbreParams
        from .render import Renderer
        from .fit import load_ref
        from .marinas_score import marinas_score
        r = Renderer(); trials = []
        for cls in ("lead-voice", "other-sustain"):
            lib = self.lib.get(cls, {})
            if lib.get("status") != "ok" or cls not in self.classes:
                continue
            base = next(p for p in lib["presets"] if p["name"].endswith("flute-F"))
            opt = min((p for p in lib["presets"] if p is not base), key=lambda p: p["train_loss"], default=None)
            if opt is None:
                continue
            for it in self.classes[cls]["train"][:2] + self.classes[cls]["held"]:
                cands = {}
                for nm, pr in (("flute-F", base), ("flute-opt", opt)):
                    y = r.render(it["score"], TimbreParams(pr["values"], pr["gains"]), None, self.seed)
                    cands[nm] = y[:len(it["ref"])]
                n = min(len(v) for v in cands.values())
                trials.append({"name": f"{cls} {it['id']}", "reference": it["ref"][:n], "candidates": {k: v[:n] for k, v in cands.items()}})
            if cls == "lead-voice":
                try:
                    g = self.best_params("marinas")[0]
                    ref = load_ref(CLIP); cands = {}
                    for nm, pr in (("flute-F", base), ("flute-opt", opt)):
                        p = TimbreParams({**g.values, **{k: v for k, v in pr["values"].items() if k.startswith("flute.")}}, g.gains)
                        cands[nm] = r.render(marinas_score(), p, None, self.seed)
                    n = min(len(ref), *(len(v) for v in cands.values()))
                    trials.append({"name": "marinas G1 with each flute", "reference": ref[:n], "candidates": {k: v[:n] for k, v in cands.items()}})
                except Exception:
                    self.log(f"flute-ab marinas trial failed: {traceback.format_exc()[-200:]}")
        if trials:
            blindab.build_set(self.out / "ab" / "flute", trials, sr=SR, seed=self.seed, title="Flute: F baseline vs optimised (blind)")
        self.n_flute_trials = len(trials)

    def demo(self, r, inst, p, d, name):
        """Solo of the first train excerpt's score, plus a new melody spanning the instrument's range."""
        from .events import Note, Score
        res = {}
        it = d["train"][0]
        res["solo"] = str(self.write_wav(f"demos/{name}-solo.wav", r.render(it["score"], p, None, self.seed)).relative_to(self.out))
        rng = np.random.default_rng(7)
        lo, hi = {"bass": (31, 55), "drum": (40, 70), "woodblock": (55, 90), "tone": (48, 76), "flute": (60, 84)}.get(inst, (48, 72))
        scale = [0, 2, 3, 5, 7, 8, 10]
        pitches = [lo + 12 * (o) + s for o in range((hi - lo) // 12 + 1) for s in scale if lo + 12 * o + s <= hi]
        up = pitches + pitches[::-1][1:]
        notes, t = [], 0.3
        for i, m in enumerate(up):
            dur = [0.25, 0.5, 0.25, 1.0][i % 4]
            vel = [0.5, 1.0, 0.7, 0.3][i % 4] * (0.26 if inst != "flute" else 1.0)
            notes.append(Note(inst, float(m), t, dur, vel))
            t += dur + 0.05
        res["melody"] = str(self.write_wav(f"demos/{name}-newmelody.wav", r.render(Score(tuple(notes), t + 1.0), p, None, self.seed)).relative_to(self.out))
        return res

    def track_ab(self):
        from . import blindab, score as S
        from .params import TimbreParams
        from .render import Renderer
        r = Renderer(); trials = []
        for tr in self.tracks:
            for cls, d in self.classes.items():
                items = [i for i in d["train"] + d["held"] if i["excerpt"]["track"] == tr]
                lib = self.lib.get(cls, {})
                if not items or lib.get("status") != "ok":
                    continue
                it = items[0]; cands = {}
                for pr in lib["presets"][:4]:
                    p = TimbreParams(pr["values"], pr["gains"])
                    y = r.render(it["score"], p, None, self.seed)
                    n = min(len(y), len(it["ref"])); cands[pr["name"]] = y[:n]
                trials.append({"name": f"{tr} {cls} {it['id']}", "reference": it["ref"][:n], "candidates": cands})
                break
        if trials:
            blindab.build_set(self.out / "ab" / "tracks", trials, sr=SR, seed=self.seed, title="Per-track: auto-transcribed excerpt vs class presets (blind)")
        self.n_track_trials = len(trials)

    def listen(self):
        o = self.out; L = ["# LISTEN index", "", f"Run until {self.until:%H:%M}; generated {dt.datetime.now():%Y-%m-%d %H:%M}. "
             "Blind pages hide labels; keys are `ab/*-key.json` (open after listening).", ""]
        L += ["## Marinas (sabgm_t0, clip vs F and G candidates)", "", "- Blind A/B: [ab/marinas/index.html](ab/marinas/index.html), key [ab/marinas-key.json](ab/marinas-key.json)",
              "- Scores (multi-dimensional, per span): [marinas-scores.json](marinas-scores.json); params in `renders/*.params.json`"]
        for p in sorted((o / "renders").glob("marinas-G*.wav")):
            L.append(f"- [{p.name}](renders/{p.name})")
        L += ["", "## Instrument classes (shared across the 10 tracks)", ""]
        lib = json.loads((o / "library.json").read_text()) if (o / "library.json").exists() else {}
        for cls, v in lib.items():
            if v.get("status") != "ok":
                L.append(f"- {cls}: {v.get('status')} {v.get('error') or ''}"[:200]); continue
            L.append(f"### {cls} ({v['instrument']}), {v['rounds']} rounds, {v['seconds']:.0f}s, clusters {v['clusters']}")
            for pr in v["presets"]:
                held = "; ".join(f"{h['excerpt']}: " + " ".join(f"{k}={x:.3g}" for k, x in h["scores"].items()) for h in pr["heldout"]) or "no held-out"
                L.append(f"- **{pr['name']}** train loss {pr['train_loss']:.4f}; [solo]({pr['demo']['solo']}), [new melody]({pr['demo']['melody']}); held-out {held}")
            L.append("")
        L += ["## Flute: F baseline vs optimised", "", "- [ab/flute/index.html](ab/flute/index.html), key [ab/flute-key.json](ab/flute-key.json)", "",
              "## Per-track A/B", "", "- [ab/tracks/index.html](ab/tracks/index.html), key [ab/tracks-key.json](ab/tracks-key.json)", "",
              "## Run record", ""]
        for j in self.job_ids():
            r = self.jload(j)
            if r:
                L.append(f"- {j}: rounds {r['rounds']}, {r['seconds']:.0f}s, fails {r['fails']}" + (f", last error: {r.get('error','')[-120:]!r}" if r.get('error') else ""))
        if (o / "failures.log").exists():
            L.append("- failures kept in `failures.log`")
        (o.parent / "LISTEN.md").write_text("\n".join(L) + "\n")
        (o / "LISTEN.md").write_text("\n".join(L) + "\n")

    def run(self):
        marker = self.out / "FINISHED"
        if marker.exists():
            self.log("already finished", True); return
        self.log(f"start until {self.until:%m-%d %H:%M} smoke={self.smoke}", True)
        self.prepare()
        self.optimise()
        self.step("marinas", self.finalize_marinas)
        self.step("classes", self.finalize_classes)
        if not hasattr(self, "lib"):
            lp = self.out / "library.json"; self.lib = json.loads(lp.read_text()) if lp.exists() else {}
        self.step("tracks-ab", self.track_ab)
        self.step("flute-ab", self.flute_ab)
        self.listen()
        steps = {"marinas", "classes", "tracks-ab", "flute-ab"}
        missing = sorted(steps - {p.name[5:-5] for p in self.out.glob("step-*.done")})
        att = self.out / "attempts.txt"
        n = int(att.read_text() or 0) + 1 if att.exists() else 1
        att.write_text(str(n))
        if missing and n < 3:
            self.log(f"steps missing {missing}, attempt {n}: will retry on restart", True)
            return
        marker.write_text(f"{dt.datetime.now().isoformat()}\n")
        self.log("FINISHED", True)


def parse_until(s):
    if "T" in s or "-" in s:
        return dt.datetime.fromisoformat(s)
    h, m = map(int, s.split(":")); now = dt.datetime.now()
    t = now.replace(hour=h, minute=m, second=0, microsecond=0)
    return t if t > now else t + dt.timedelta(days=1)


def status(out):
    o = Path(out); L = []
    jobs = sorted((o / "jobs").glob("*.json"))
    L.append(f"{dt.datetime.now():%H:%M} {'FINISHED' if (o / 'FINISHED').exists() else 'running/none'}; jobs {len(jobs)}")
    for p in jobs:
        r = json.loads(p.read_text()); st = r.get("state")
        best = f"{st['candidates'][0]['loss']:.4f}" if st else "-"
        L.append(f"  {p.stem}: round {r['rounds']} best {best} fails {r['fails']}{' (fixed preset, frozen timbre: not an error)' if 'fixed preset' in r.get('error', '') else ''} {r['seconds']:.0f}s")
    L.append("steps done: " + ", ".join(sorted(p.name[5:-5] for p in o.glob("step-*.done"))))
    fl = o / "failures.log"
    L.append(f"failures logged: {fl.read_text().count(chr(10)) if fl.exists() else 0} lines; last log: " +
             (((o / 'night.log').read_text().splitlines() or ['-'])[-1] if (o / 'night.log').exists() else '-'))
    print("\n".join(L[:14]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cmd", choices=["run", "status"])
    ap.add_argument("--out", default=str(ROOT / "scratch/marinas-lab/night"))
    ap.add_argument("--until", default="07:30", help="HH:MM local (next occurrence) or ISO datetime")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--tracks", nargs="*", default=list(TRACKS))
    ap.add_argument("--reserve-min", type=int, default=25)
    a = ap.parse_args()
    if a.cmd == "status":
        status(a.out)
    else:
        Night(a.out, parse_until(a.until), a.smoke, a.tracks, reserve_min=a.reserve_min).run()
