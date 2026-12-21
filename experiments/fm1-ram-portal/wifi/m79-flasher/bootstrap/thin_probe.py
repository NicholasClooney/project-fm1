"""Size probe (M82): what the device saves if the page does the package parsing and CRC checks.

    python3 -B wifi/m79-flasher/bootstrap/thin_probe.py [--write] [--hub]   (experiment root, toolchain set)

Builds the bootstrap flasher with engine.rs reduced to a thin device: feed() only counts bytes (no
identity, header, member or ota CRC checks, no per-sector CRC-32 table), finish() returns the fixed
plan, apply() keeps the guard, the erase/program and the read-back compare. It is a MEASUREMENT,
not a safe design: the device would trust whatever the page sends (the guard still bounds writes).
Output app under scratch/m82-bootstrap/thin-<mode>/. The default build is untouched.
"""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, "wifi/m79-flasher/bootstrap")
spec = importlib.util.spec_from_file_location("bb", "wifi/m79-flasher/bootstrap/build_bootstrap.py")
bb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bb)
m79 = bb.m79
real_overlay = m79.overlay


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"unexpected engine source at {old[:40]!r}")
    return text.replace(old, new)


def thin(root, write, hub=False):
    real_overlay(root, write, hub)
    path = root / "apps/wifi/install.rs"
    t = path.read_text()
    t = once(t, "        self.phase = Phase::Closed;\n        if data.len() > (self.len - self.pos) as usize {\n            return Err(\"extra input\");\n        }\n",
             "        self.phase = Phase::Closed;\n        if data.len() > (self.len - self.pos) as usize {\n            return Err(\"extra input\");\n        }\n        self.pos += data.len() as u32;\n        self.phase = Phase::Checking;\n        if self.pos != 0 { return Ok(()); }\n")
    t = once(t, "        if self.raw != word(&self.metadata[68..]) {\n            return Err(\"member CRC\");\n        }\n        if self.ota != 0 && self.ota_crc_run != self.ota_crc {\n            return Err(\"ota.bin CRC\");\n        }\n", "")
    t = once(t, "        if !bytes.iter().copied().fold(!0, crc32) != self.checks[index as usize] {\n            return Err(\"sector CRC\");\n        }\n", "")
    path.write_text(t)


m79.overlay = thin
bb.main_args = None
if __name__ == "__main__":
    args = sys.argv[1:]
    write, hub = "--write" in args, "--hub" in args
    mode = "thin-" + ("write" if write else "dry") + ("-hub" if hub else "")
    import json
    print(mode, json.dumps(bb.build(write, bb.DEFAULT_URL, Path("scratch/m82-bootstrap") / mode, hub), indent=1))
