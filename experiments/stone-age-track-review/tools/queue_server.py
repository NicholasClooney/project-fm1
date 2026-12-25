#!/usr/bin/env python3
"""The review page's own small local server.

Serves the site, the queue's audio, and two endpoints:

    GET  /api/queue     items and entrance candidates with their latest verdicts
    POST /api/verdict   append one verdict to scratch/verdicts.jsonl

Any agent reads the verdict file; nothing depends on tmux-agents. With --notify-from
and `tmux-ask` on PATH, an item's owner also gets a quiet note.

    python3 -I tools/queue_server.py --bind 0.0.0.0 --port 8799
"""
import argparse
import json
import mimetypes
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import listening_queue as lq  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MAX_BODY = 64 * 1024
mimetypes.add_type("audio/mp4", ".m4a")
mimetypes.add_type("font/ttf", ".ttf")


def tmux_notifier(sender, run=subprocess.run, which=shutil.which):
    """A notify function that sends a tmux-ask note as `sender`, or None without tmux-agents.

    The server is not an agent, so notes go out under the name of the agent that
    started it, to owners that agent is connected to. A note that fails is dropped:
    the verdict file is the record.
    """
    if not sender or not which("tmux-ask"):
        return None

    def notify(row):
        if not row.get("owner"):
            return
        command = ["tmux-ask", "--from", sender, "--note", row["owner"]]
        if row.get("mission"):
            command += ["--mission", row["mission"]]
        command.append("ear verdict: " + lq.verdict_line(row))
        run(command, capture_output=True, timeout=10, check=False)
    return notify


def safe_file(base, relative):
    """The file under base that a URL path names, or None if it escapes or is missing."""
    base = Path(base).resolve()
    target = (base / relative).resolve()
    if base != target and base not in target.parents:
        return None
    return target if target.is_file() else None


def make_server(*, site=ROOT / "site", data=ROOT / "scratch" / "queue",
                verdicts=ROOT / "scratch" / "verdicts.jsonl", bind="127.0.0.1", port=8799,
                now=time.time, notify=None):
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def send_json(self, status, body):
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def send_file(self, path):
            size = path.stat().st_size
            start, end, status = 0, size - 1, 200
            header = self.headers.get("Range", "")
            if header.startswith("bytes=") and "," not in header:  # Safari plays audio by range
                first, _, last = header[6:].partition("-")
                try:
                    if first:
                        start, end = int(first), int(last) if last else size - 1
                    else:
                        start = max(0, size - int(last))
                    end = min(end, size - 1)
                    if start > end:
                        raise ValueError
                    status = 206
                except ValueError:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
            self.send_response(status)
            self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(end - start + 1))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Cache-Control", "no-cache")
            if status == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            if self.command == "HEAD":
                return
            with path.open("rb") as handle:
                handle.seek(start)
                try:
                    self.wfile.write(handle.read(end - start + 1))
                except (BrokenPipeError, ConnectionResetError):  # the player stopped loading
                    self.close_connection = True

        def do_GET(self):
            path = unquote(urlsplit(self.path).path)
            if path == "/api/queue":
                with lock:
                    return self.send_json(200, lq.queue_state(data, verdicts))
            if path.startswith("/queue-data/"):
                relative = path[len("/queue-data/"):]
                allowed = relative.startswith(("media/", "entrances/")) and \
                    Path(relative).suffix.lower() in lq.AUDIO_SUFFIXES
                found = safe_file(data, relative) if allowed else None
            else:
                found = safe_file(site, "index.html" if path == "/" else path.lstrip("/"))
            if found is None:
                return self.send_json(404, {"error": "not found"})
            self.send_file(found)

        do_HEAD = do_GET

        def do_POST(self):
            if urlsplit(self.path).path != "/api/verdict":
                return self.send_json(404, {"error": "not found"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = -1
            if not 0 < length <= MAX_BODY:
                self.close_connection = True
                return self.send_json(400, {"error": "bad length"})
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                with lock:
                    row = lq.record_verdict(data, verdicts, payload, now=now)
            except (lq.QueueError, ValueError) as error:
                return self.send_json(400, {"error": str(error)})
            if notify:
                try:
                    notify(row)
                except Exception:  # the note is optional; the verdict is already saved
                    pass
            self.send_json(200, {"saved": row})

    return ThreadingHTTPServer((bind, port), Handler)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8799)
    parser.add_argument("--site", default=str(ROOT / "site"))
    parser.add_argument("--data", default=str(ROOT / "scratch" / "queue"))
    parser.add_argument("--verdicts", default=str(ROOT / "scratch" / "verdicts.jsonl"))
    parser.add_argument("--notify-from", help="optional: your agent name, to also send each verdict "
                        "to the item's owner as a tmux-ask note (needs tmux-agents)")
    args = parser.parse_args(argv)
    notify = tmux_notifier(args.notify_from)
    server = make_server(site=Path(args.site), data=Path(args.data), verdicts=Path(args.verdicts),
                         bind=args.bind, port=args.port, notify=notify)
    print(f"listening queue on http://{args.bind}:{args.port}/queue.html", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
