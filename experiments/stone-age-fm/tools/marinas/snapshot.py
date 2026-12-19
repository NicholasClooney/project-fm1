"""Snapshot of the overnight run, without disturbing it.

    nice -n 19 ../../scratch/marinas-lab/venv/bin/python -m tools.marinas.snapshot [--night DIR] [--out DIR]

Copies the job checkpoints (read only, they are written atomically) and reuses the night finalize/render
code on the copy: Marinas G vs the original clip, each class's best presets (solo + new melody), and
flute-F vs the optimised flute. Renders take score + params + seed only. Writes LISTEN-now.md under --out.
"""
from __future__ import annotations
import argparse, datetime as dt, json, shutil
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from . import night as N
from . import score as S


class Snapshot(N.Night):
    def __init__(self, night_dir, out, **kw):
        super().__init__(out, dt.datetime.now(), **kw)
        self.reserve = dt.timedelta(0)
        src = Path(night_dir)
        for p in (src / "jobs").glob("*.json"):
            shutil.copy(p, self.jobs_dir / p.name)
        fl = self.out / "flute-F"
        if (src / "flute-F").exists() and not fl.exists():
            shutil.copytree(src / "flute-F", fl)

    def pair(self, name, a, b, labels):
        """Plain labelled equal-loudness pair as two wavs."""
        n = min(len(a), len(b))
        xa, xb = S.match_loudness([a[:n], b[:n]], N.SR)
        g = 0.9 / max(np.abs(xa).max(), np.abs(xb).max(), 1e-9)   # common gain keeps the pair equal
        xa, xb = xa * g, xb * g
        out = []
        for lab, x in zip(labels, (xa, xb)):
            p = self.out / "pairs" / f"{name}-{lab}.wav"; p.parent.mkdir(exist_ok=True)
            wavfile.write(p, N.SR, x.astype(np.float32)); out.append(p)
        return out

    def run_snapshot(self):
        from .fit import load_ref
        from .render import Renderer
        from .params import TimbreParams
        self.prepare()
        for d in self.classes.values():
            d["held"] = []          # skip the slow held-out refits in a snapshot
        self.finalize_marinas()
        self.finalize_classes()
        self.lib = json.loads((self.out / "library.json").read_text())
        pairs = {}
        ref = load_ref(N.CLIP)
        g = self.out / "renders" / "marinas-G1.wav"
        _, y = wavfile.read(g)
        pairs["marinas"] = self.pair("marinas", ref, y.astype(float), ("original", "G"))
        r = Renderer()
        lib = self.lib.get("lead-voice", {})
        if lib.get("status") == "ok" and "lead-voice" in self.classes:
            base = next((p for p in lib["presets"] if p["name"].endswith("flute-F")), None)
            opt = min((p for p in lib["presets"] if p is not base), key=lambda p: p["train_loss"], default=None)
            if base and opt:
                it = self.classes["lead-voice"]["train"][0]
                ys = [r.render(it["score"], TimbreParams(p["values"], p["gains"]), None, self.seed) for p in (base, opt)]
                pairs["flute"] = self.pair("flute", ys[0], ys[1], ("F-old", "optimised"))
        self.write_listen(pairs)
        return pairs

    def best_presets(self):
        for cls, v in self.lib.items():
            if v.get("status") != "ok":
                continue
            ps = [p for p in v["presets"] if not p["name"].endswith("flute-F")]
            if ps:
                yield cls, v, min(ps, key=lambda p: p["train_loss"])

    def write_listen(self, pairs):
        rel = lambda p: Path(p).relative_to(self.out.parent) if Path(p).is_absolute() else Path(p)
        L = [f"# Listen now ({dt.datetime.now():%H:%M})", "",
             "Snapshot of the current best checkpoints; the overnight run is untouched. Renders use score + params + seed only. "
             "Non-Marinas classes use a rough auto-transcription, so expect wrong notes.", "",
             "## Marinas G vs original (equal loudness, labelled)", ""]
        if "marinas" in pairs:
            L += [f"- original: `{rel(pairs['marinas'][0])}`", f"- G: `{rel(pairs['marinas'][1])}`"]
        L += ["- blind version: `work/ab/marinas/index.html`, key `work/ab/marinas-key.json`", "", "## Best preset per class", ""]
        for cls, v, p in self.best_presets():
            L.append(f"- {cls} ({v['instrument']}, round {v['rounds']}, loss {p['train_loss']:.3f}): "
                     f"solo `work/{p['demo']['solo']}`, new melody `work/{p['demo']['melody']}`")
        if "flute" in pairs:
            L += ["", "## Flute: F (old) vs optimised (equal loudness, labelled)", "",
                  f"- F old: `{rel(pairs['flute'][0])}`", f"- optimised: `{rel(pairs['flute'][1])}`"]
        (self.out.parent / "LISTEN-now.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--night", default=str(N.ROOT / "scratch/marinas-lab/night"))
    ap.add_argument("--out", default=str(N.ROOT / "scratch/marinas-lab/now/work"))
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    pairs = Snapshot(a.night, a.out).run_snapshot()
    print("done", {k: [str(p) for p in v] for k, v in pairs.items()})
