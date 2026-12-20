"""Stage only the in-memory host adapter and instrument a disposable HTTP copy."""
from io import BytesIO
from pathlib import Path
import shutil
import subprocess
import tempfile

from monitor import monitor

phase = Path("rust-poc/phase35")
debug = phase / "usb-debug"


def inject(old, new):
    global http
    if http.count(old) != 1:
        raise ValueError(f"review HTTP hook: {old}")
    http = http.replace(old, new)


http = (phase / "http.rs").read_text()
inject("    next: usize,", "    next: usize,\n    pub trace: [crate::Trace; tcp::CONNS],")
inject("next: 0,", "next: 0, trace: [crate::Trace::EMPTY; tcp::CONNS],")
inject("self.owner = Some(i);", "self.owner = Some(i); self.trace[i].start();")
inject("self.rx.feed(bytes)?;", "self.rx.feed(bytes)?; self.trace[i].feed(ms, bytes.len());")
inject("if s.slots[i].id != id {", """if s.slots[i].id != id {
            s.trace[i].end(ms, if id == 0 { Reason::Lost } else { Reason::Replaced });""")
inject("t.abort(w, i);", "s.trace[i].end(ms, Reason::Idle); t.abort(w, i);")
inject("if matches!(stage, Stage::Reply(..)) {", """if let Stage::Reply(code, _) = stage {
                s.trace[i].reply(ms);
                if code != 200 && fin && n == available && s.owner == Some(i) {
                    s.trace[i].fault();
                }""")
inject("send(t, w, i, &mut s.slots[i], code, cursor, ms);", """send(t, w, i, &mut s.slots[i], code, cursor, ms);
            if matches!(s.slots[i].stage, Stage::Done) { s.trace[i].done(ms); }""")

host = (phase / "host.rs").read_text()
adapter = host[host.index("mod tcp {"):host.index("fn main()")]
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    for name in ("receiver.rs", "progress.rs", "index.html", "../backup/apps/wifi/wire.rs"):
        shutil.copy(phase / name, root)
    (root / "http.rs").write_text("use crate::Reason;\n" + http)
    (root / "main.rs").write_text(adapter + (debug / "probe.rs").read_text())
    subprocess.run(["rustc", "--edition=2024", "main.rs"], cwd=root, check=True)
    frames = subprocess.check_output(["./main"], cwd=root)

bad = (b"TEST_123\n" + b"x" * 96 + frames.splitlines(keepends=True)[0]
       + frames.replace(b"U1 ", b"U1 9999999999 ")
       + b"U1 1 0 1048577 0 - - Lost 1\nU1 2 0 1 1 - - TEST_123 2\n")
assert not list(monitor(BytesIO(bad)))
records = list(monitor(BytesIO(frames)))
assert len(records) == 5 and "bytes=1048576" in records[1]
assert "Reply=- Done=- stop=Idle" in records[2]
assert len(list(monitor(BytesIO(b"U1 0 1 0 - - - - -\r\n")))) == 1
print(frames.decode("ascii"), end="")
