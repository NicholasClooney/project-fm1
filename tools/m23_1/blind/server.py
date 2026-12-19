"""Blind-listening server: static page, anonymous audio slots, results saved next to the manifest.

    python tools/m23_1/blind/server.py --manifest scratch/m23-1-out/blind/manifest.json [--port 8023] [--seed N]

Manifest: {"reference": {"file": "ref.wav"}, "candidates": [{"id": "d-modal-1", "file": "..."}],
"loop": {"start": 0.0, "end": 2.0}}. Files are relative to the manifest. A candidate or the reference
may carry "gain_db"; otherwise it is computed (loudness match to -23 LUFS-ish). Candidate ids and
file names never reach the page: it sees slots A, B, C... in a per-session shuffle. The session
(shuffle, ratings, ranking) is saved to results-<session>.json next to the manifest; a restart
resumes the newest session unless --new is given.
"""
import argparse
import json
import random
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import loudness  # noqa: E402

HERE = Path(__file__).resolve().parent
SLOTS = "ABCDEFGH"
STATIC = {"/": "index.html", "/index.html": "index.html", "/app.js": "app.js"}
TYPES = {".html": "text/html", ".js": "text/javascript", ".wav": "audio/wav", ".json": "application/json"}


class Session:
    def __init__(self, manifest_path, seed=None, new=False, clock=time.time):
        self.manifest_path = Path(manifest_path)
        self.dir = self.manifest_path.parent
        self.manifest = json.loads(self.manifest_path.read_text())
        self.lock = threading.Lock()
        cands = self.manifest["candidates"]
        if not 1 <= len(cands) <= len(SLOTS):
            raise ValueError(f"need 1..{len(SLOTS)} candidates")
        existing = sorted(self.dir.glob("results-*.json"))
        if existing and not new:
            self.path = existing[-1]
            self.data = json.loads(self.path.read_text())
        else:
            order = list(range(len(cands)))
            random.Random(seed).shuffle(order)
            sid = time.strftime("%Y%m%dT%H%M%S", time.gmtime(clock()))
            self.path = self.dir / f"results-{sid}.json"
            self.data = {"session": sid, "mapping": {SLOTS[i]: cands[n]["id"] for i, n in enumerate(order)},
                         "ratings": {}, "ranking": [], "notes": "", "complete": False}
            self._save()
        self.files = {"ref": self._entry(self.manifest["reference"])}
        by_id = {c["id"]: c for c in cands}
        for slot, cid in self.data["mapping"].items():
            self.files[slot] = self._entry(by_id[cid])

    def _entry(self, item):
        path = self.dir / item["file"]
        gain = item["gain_db"] if "gain_db" in item else loudness.gain_db_for(path)
        return {"path": path, "gain_db": gain}

    def _save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2))
        tmp.replace(self.path)

    def public(self):
        """What the page may see: no candidate ids, no file names."""
        d = self.data
        return {"session": d["session"], "loop": self.manifest.get("loop"), "loops": self.manifest.get("loops", []),
                "reference": {"url": "/audio/ref", "gain_db": self.files["ref"]["gain_db"]},
                "slots": [{"slot": s, "url": f"/audio/{s}", "gain_db": self.files[s]["gain_db"]}
                          for s in d["mapping"]],
                "state": {k: d[k] for k in ("ratings", "ranking", "notes", "complete")}}

    def update(self, body):
        slots = set(self.data["mapping"])
        ratings = {s: int(v) for s, v in body.get("ratings", {}).items() if s in slots and 1 <= int(v) <= 5}
        ranking = [s for s in body.get("ranking", []) if s in slots]
        if len(set(ranking)) != len(ranking):
            raise ValueError("ranking repeats a slot")
        with self.lock:
            self.data.update(ratings=ratings, ranking=ranking, notes=str(body.get("notes", "")),
                             complete=bool(body.get("complete", False)))
            self._save()
        return self.data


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
                name = STATIC[path]
                return self._send(200, (HERE / name).read_bytes(), TYPES[Path(name).suffix])
            if path == "/api/session":
                return self._send(200, json.dumps(session.public()).encode(), TYPES[".json"])
            if path.startswith("/audio/") and path[7:] in session.files:
                return self._send(200, session.files[path[7:]]["path"].read_bytes(), "audio/wav")
            self._send(404, b"not found", "text/plain")

        def do_POST(self):
            if self.path != "/api/results":
                return self._send(404, b"not found", "text/plain")
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                session.update(body)
            except (ValueError, TypeError, KeyError) as e:
                return self._send(400, json.dumps({"error": str(e)}).encode(), TYPES[".json"])
            self._send(200, b'{"ok": true}', TYPES[".json"])

    return ThreadingHTTPServer((host, port), Handler)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--port", type=int, default=8023)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--host", default="127.0.0.1", help="bind address; 0.0.0.0 to open from a phone on the LAN")
    ap.add_argument("--new", action="store_true", help="start a fresh session instead of resuming")
    args = ap.parse_args()
    session = Session(args.manifest, seed=args.seed, new=args.new)
    server = make_server(session, args.port, args.host)
    print(f"blind page: http://127.0.0.1:{server.server_port}/  results: {session.path}")
    server.serve_forever()


if __name__ == "__main__":
    main()
