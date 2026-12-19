"""Blind review server (stdlib only).

    uv run python -m review [--round N | --data-dir scratch/review] [--port 8028] [--new]

Data dir: manifest.json, the reference WAV and candidates/*.wav. See docs/technical/review-page.md.
The page sees shuffled slots (A, B, ...), never candidate ids or file names. The hidden mapping is
kept in <data-dir>/mapping.json and ratings in <data-dir>/results.json (rewritten after every
rating). A restart resumes the same shuffle and ratings unless --new is given.
"""
import argparse
import json
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
SLOTS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript")}
TAGS = ["bright", "muddy", "thin", "harsh", "wrong notes", "good timbre", "good groove", "too busy", "too quiet", "boring"]


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(path)


class Session:
    def __init__(self, data_dir, seed=None, new=False, clock=time.time, round_no=None):
        self.round = round_no
        self.dir = Path(data_dir)
        # manifest and WAVs sit at the root of the data dir, or inside its candidates/ folder
        self.base = self.dir if (self.dir / "manifest.json").exists() else self.dir / "candidates"
        self.manifest = json.loads((self.base / "manifest.json").read_text())
        self.cands = {c["id"]: c for c in self.manifest["candidates"]}
        if len(self.cands) != len(self.manifest["candidates"]) or len(self.cands) > len(SLOTS):
            raise ValueError("candidate ids must be unique, at most 26")
        self.lock = threading.Lock()
        self.clock = clock
        self.map_path, self.res_path = self.dir / "mapping.json", self.dir / "results.json"
        mapping = None
        if self.map_path.exists() and not new:
            m = json.loads(self.map_path.read_text())
            if sorted(m["mapping"].values()) == sorted(self.cands):
                mapping = m["mapping"]
        if mapping is None:
            # --new, or a mapping that no longer matches the manifest: keep the old files, never overwrite
            for p in (self.map_path, self.res_path):
                if p.exists():
                    p.rename(p.with_name(f"{p.stem}.{int(clock())}{p.suffix}"))
            ids = list(self.cands)
            random.Random(seed).shuffle(ids)
            mapping = {SLOTS[i]: cid for i, cid in enumerate(ids)}
            write_json(self.map_path, {"created": clock(), "mapping": mapping})
        self.mapping = mapping
        self.state = {"ratings": {}, "tags": {}, "notes": ""}
        if self.res_path.exists() and not new:
            old = json.loads(self.res_path.read_text())
            for k in self.state:
                self.state[k] = old.get(k, self.state[k])
        self.files = {"ref": self.find(self.manifest["reference"]["file"])}
        for slot, cid in mapping.items():
            c = self.cands[cid]
            self.files[slot] = self.find(c["file"])
            for i, st in enumerate(c.get("stems", [])):
                self.files[f"{slot}.{i}"] = self.find(st["file"])

    def find(self, name):
        for d in (self.base, self.base / "candidates", self.dir / "candidates", self.dir):
            if (d / name).exists():
                return d / name
        raise FileNotFoundError(name)

    def public(self):
        """What the page may see: no ids, file names, notes, kinds or reference_only flags."""
        slots = []
        for slot, cid in self.mapping.items():
            c = self.cands[cid]
            slots.append({"slot": slot, "url": f"/audio/{slot}", "gain_db": c.get("gain_db", 0),
                          "stems": [{"name": s["name"], "url": f"/audio/{slot}.{i}", "gain_db": s.get("gain_db", 0)}
                                    for i, s in enumerate(c.get("stems", []))]})
        return {"round": self.round, "window": self.manifest.get("window", {}), "reference": {"url": "/audio/ref", "gain_db": self.manifest["reference"].get("gain_db", 0)},
                "slots": slots, "tags": TAGS, "state": self.state}

    def update(self, body):
        if not isinstance(body, dict):
            raise ValueError("body must be a JSON object")
        valid = set(self.mapping)  # every candidate is rateable; reference_only is only recorded in results
        ratings = {s: int(v) for s, v in body.get("ratings", {}).items() if s in valid and 1 <= int(v) <= 5}
        tags = {s: [str(t)[:30] for t in v][:12] for s, v in body.get("tags", {}).items() if s in valid}
        with self.lock:
            self.state = {"ratings": ratings, "tags": tags, "notes": str(body.get("notes", ""))[:5000]}
            by_id = {}
            for s in sorted(valid):
                if s in ratings or tags.get(s):
                    c = self.cands[self.mapping[s]]
                    by_id[self.mapping[s]] = {"slot": s, "kind": c.get("kind"), "reference_only": bool(c.get("reference_only")), "rating": ratings.get(s), "tags": tags.get(s, [])}
            write_json(self.res_path, {"updated": self.clock(), **self.state, "by_id": by_id,
                                       "rated": len(ratings), "total": len(valid)})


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
            if path == "/api/session":
                return self._send(200, json.dumps(session.public()).encode(), "application/json")
            if path.startswith("/audio/") and path[7:] in session.files:
                return self._send(200, session.files[path[7:]].read_bytes(), "audio/wav")
            self._send(404, b"not found", "text/plain")

        def do_POST(self):
            if self.path != "/api/results":
                return self._send(404, b"not found", "text/plain")
            try:
                session.update(json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)))))
            except (ValueError, TypeError, KeyError, AttributeError) as e:
                return self._send(400, json.dumps({"error": str(e)}).encode(), "application/json")
            self._send(200, b'{"ok": true}', "application/json")

    return ThreadingHTTPServer((host, port), Handler)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data-dir", help="default scratch/review, or scratch/rounds/round<N> with --round")
    ap.add_argument("--round", type=int, help="review round N: data dir scratch/rounds/roundN, results and mapping kept per round")
    ap.add_argument("--port", type=int, default=8028)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--new", action="store_true", help="fresh shuffle and ratings (old files are renamed, not deleted)")
    args = ap.parse_args(argv)
    args.data_dir = args.data_dir or (f"scratch/rounds/round{args.round}" if args.round is not None else "scratch/review")
    session = Session(args.data_dir, seed=args.seed, new=args.new, round_no=args.round)
    server = make_server(session, args.port, args.host)
    print(f"review page: http://127.0.0.1:{server.server_port}/  data: {args.data_dir}  results: {session.res_path}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
