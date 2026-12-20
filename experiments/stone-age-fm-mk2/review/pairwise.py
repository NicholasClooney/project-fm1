"""Phone pairwise review (stdlib only).

    uv run python -m review.pairwise [--data-dir scratch/pairwise] [--port 8040] [--trials 50] [--new]

Each trial plays the original plus two 3 s clips, "which is closer to the original": A, B or same.
A Bradley-Terry fit (ties count half a win each, Gaussian prior on the scores) picks the next pair
by expected information and never repeats a pair until every pair has been asked. Data dir:
manifest.json and the pool wavs (see tools/build_pairwise_pool.py), results in results.json,
rewritten after every answer. See docs/technical/pairwise-review.md.
"""
import argparse
import json
import math
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATIC = {"/": ("pairwise.html", "text/html"), "/pairwise.js": ("pairwise.js", "text/javascript")}
PRIOR_SD = 2.0
CHOICES = ("a", "b", "same")


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(path)


def fit_bt(ids, comparisons, prior_sd=PRIOR_SD, sweeps=200):
    """MAP Bradley-Terry scores and standard errors. comparisons: [(id_a, id_b, 'a'|'b'|'same')]."""
    idx = {c: i for i, c in enumerate(ids)}
    n = len(ids)
    wins = [[0.0] * n for _ in range(n)]   # wins[i][j]: fractional wins of i over j
    for a, b, r in comparisons:
        i, j = idx[a], idx[b]
        if r == "a":
            wins[i][j] += 1
        elif r == "b":
            wins[j][i] += 1
        else:
            wins[i][j] += 0.5
            wins[j][i] += 0.5
    games = [[wins[i][j] + wins[j][i] for j in range(n)] for i in range(n)]
    theta = [0.0] * n
    prec = 1 / prior_sd ** 2
    h = [prec] * n
    for _ in range(sweeps):
        moved = 0.0
        for i in range(n):
            g, h[i] = -theta[i] * prec, prec
            for j in range(n):
                if games[i][j]:
                    p = 1 / (1 + math.exp(theta[j] - theta[i]))
                    g += wins[i][j] - games[i][j] * p
                    h[i] += games[i][j] * p * (1 - p)
            step = max(-1.0, min(1.0, g / h[i]))
            theta[i] += step
            moved = max(moved, abs(step))
        if moved < 1e-7:
            break
    mean = sum(theta) / n
    return {c: theta[i] - mean for c, i in idx.items()}, {c: 1 / math.sqrt(h[i]) for c, i in idx.items()}


def pick_pair(ids, scores, ses, counts, weights, last=(), rng=random):
    """Most informative unasked pair: p(1-p) (close scores) times the summed variance (uncertainty),
    scaled by the clips' weights. A pair is asked again only when every pair has been asked."""
    pairs = [(a, b) for i, a in enumerate(ids) for b in ids[i + 1:]]
    fresh = [p for p in pairs if counts.get(frozenset(p), 0) == 0]
    if fresh:
        pairs = fresh
    else:
        low = min(counts.get(frozenset(p), 0) for p in pairs)
        pairs = [p for p in pairs if counts.get(frozenset(p), 0) == low]
    def value(p):
        a, b = p
        q = 1 / (1 + math.exp(scores[b] - scores[a]))
        v = q * (1 - q) * (ses[a] ** 2 + ses[b] ** 2) * (weights[a] + weights[b]) / 2
        return v * (0.5 if set(p) & set(last) else 1.0) * (1 + 0.02 * rng.random())
    a, b = max(pairs, key=value)
    return (a, b) if rng.random() < 0.5 else (b, a)


class PairSession:
    def __init__(self, data_dir, trials=50, seed=None, new=False, clock=time.time):
        self.dir, self.trials, self.clock = Path(data_dir), trials, clock
        self.rng = random.Random(seed)
        self.lock = threading.Lock()
        man = json.loads((self.dir / "manifest.json").read_text())
        self.manifest = man
        self.clips = {c["id"]: c for c in man["clips"]}
        if len(self.clips) != len(man["clips"]) or len(self.clips) < 2:
            raise ValueError("clip ids must be unique and there must be at least two")
        self.ids = sorted(self.clips)
        self.codes = {c: f"k{i + 1:02d}" for i, c in enumerate(self.rng.sample(self.ids, len(self.ids)))}
        self.files = {"orig": self.find(man["original"]["file"])}
        for c in self.ids:
            self.files[self.codes[c]] = self.find(self.clips[c]["file"])
        self.res_path = self.dir / "results.json"
        self.answers = []       # {"a": id, "b": id, "choice": ..., "t": clock}
        self.created = clock()
        if self.res_path.exists():
            if new:
                self.res_path.rename(self.res_path.with_name(f"results.{int(clock())}.json"))
            else:
                old = json.loads(self.res_path.read_text())
                if set(old.get("clips", [])) == set(self.ids):
                    self.answers, self.created = old["answers"], old.get("created", self.created)
                    self.codes = old.get("codes", self.codes)
                    self.files = {"orig": self.files["orig"], **{self.codes[c]: self.find(self.clips[c]["file"]) for c in self.ids}}
                else:
                    self.res_path.rename(self.res_path.with_name(f"results.{int(clock())}.json"))
        self.current = None

    def find(self, name):
        for d in (self.dir, self.dir / "clips"):
            if (d / name).exists():
                return d / name
        raise FileNotFoundError(name)

    def fit(self):
        return fit_bt(self.ids, [(a["a"], a["b"], a["choice"]) for a in self.answers])

    def counts(self):
        out = {}
        for a in self.answers:
            k = frozenset((a["a"], a["b"]))
            out[k] = out.get(k, 0) + 1
        return out

    def trial(self):
        with self.lock:
            if len(self.answers) >= self.trials:
                self.current = None
                return None
            if self.current is None:
                scores, ses = self.fit()
                last = (self.answers[-1]["a"], self.answers[-1]["b"]) if self.answers else ()
                weights = {c: self.clips[c].get("weight", 1.0) for c in self.ids}
                a, b = pick_pair(self.ids, scores, ses, self.counts(), weights, last, self.rng)
                self.current = {"n": len(self.answers), "a": a, "b": b}
            return self.current

    def answer(self, body):
        if not isinstance(body, dict):
            raise ValueError("body must be a JSON object")
        cur, choice = self.current, body.get("choice")
        if choice not in CHOICES and choice != "undo":
            raise ValueError("choice must be a, b, same or undo")
        with self.lock:
            if choice == "undo":
                if self.answers:
                    self.answers.pop()
                self.current = None
            else:
                if cur is None or body.get("n") != cur["n"]:
                    raise ValueError("stale trial")
                self.answers.append({"a": cur["a"], "b": cur["b"], "choice": choice, "t": self.clock()})
                self.current = None
            self.save()

    def ranking(self):
        scores, ses = self.fit()
        n = {c: 0 for c in self.ids}
        for a in self.answers:
            n[a["a"]] += 1
            n[a["b"]] += 1
        order = sorted(self.ids, key=lambda c: -scores[c])
        return [{"code": self.codes[c], "score": round(scores[c], 3), "se": round(ses[c], 3), "n": n[c]} for c in order]

    def state(self):
        """What the page may see: opaque codes only, never ids, kinds or file names."""
        t = self.trial()
        return {"original": "/audio/orig", "clips": [{"code": self.codes[c], "url": f"/audio/{self.codes[c]}"} for c in self.ids],
                "window": self.manifest.get("window", {}), "total": self.trials, "done": len(self.answers),
                "trial": None if t is None else {"n": t["n"], "a": self.codes[t["a"]], "b": self.codes[t["b"]]},
                "ranking": self.ranking(), "elapsed": self.clock() - self.created}

    def save(self):
        scores, ses = self.fit()
        write_json(self.res_path, {"updated": self.clock(), "created": self.created, "clips": self.ids, "codes": self.codes,
                                   "answers": self.answers, "done": len(self.answers), "total": self.trials,
                                   "ranking": [{"id": c, "kind": self.clips[c].get("kind"), "label": self.clips[c].get("label"),
                                                "score": round(scores[c], 4), "se": round(ses[c], 4)}
                                               for c in sorted(self.ids, key=lambda c: -scores[c])]})


def make_server(session, port=0, host="127.0.0.1"):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, body, ctype):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path in STATIC:
                name, ctype = STATIC[path]
                return self._send(200, (HERE / name).read_bytes(), ctype)
            if path == "/favicon.ico":
                return self._send(204, b"", "image/x-icon")
            if path == "/api/state":
                return self._send(200, json.dumps(session.state()).encode(), "application/json")
            if path.startswith("/audio/") and path[7:] in session.files:
                return self._send(200, session.files[path[7:]].read_bytes(), "audio/wav")
            self._send(404, b"not found", "text/plain")

        def do_POST(self):
            if self.path != "/api/answer":
                return self._send(404, b"not found", "text/plain")
            try:
                session.answer(json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)))))
            except (ValueError, TypeError, KeyError, AttributeError) as e:
                return self._send(400, json.dumps({"error": str(e)}).encode(), "application/json")
            self._send(200, json.dumps(session.state()).encode(), "application/json")

    return ThreadingHTTPServer((host, port), Handler)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data-dir", default="scratch/pairwise")
    ap.add_argument("--port", type=int, default=8040)
    ap.add_argument("--trials", type=int, default=50)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--new", action="store_true", help="start over (the old results file is renamed, not deleted)")
    args = ap.parse_args(argv)
    session = PairSession(args.data_dir, trials=args.trials, seed=args.seed, new=args.new)
    server = make_server(session, args.port, args.host)
    print(f"pairwise page: http://127.0.0.1:{server.server_port}/  results: {session.res_path}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
