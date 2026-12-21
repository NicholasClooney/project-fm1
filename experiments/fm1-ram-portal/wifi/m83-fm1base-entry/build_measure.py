#!/usr/bin/env python3 -B
"""M83: measure the flash and RAM cost of a wireless-update entry in fm1-base firmware (scratch only, nothing shipped).

Usage (from the repo root):
  python3 -B wifi/m83-fm1base-entry/build_measure.py --tp DIR [--toolchain BIN] [--work scratch/m83/work] [--only NAME,...]

DIR is a Sleep 3 tree (base/, firmware/, src/); base/.venv with Pillow must exist (`uv sync --frozen` in base/).
The pi32v2-llvm bin/ comes from --toolchain or FM1B_OPEN_TC. The build is fm1-base's own tools/build.py with
toolchain = "open" (no JieLi libraries, which the own BLE and Wi-Fi stacks do not need). The package step needs three
JieLi SDK files that are not here: empty stand-ins make it fail AFTER the app is linked and sized, so no package
exists and nothing can be flashed. Results go to <work>/results.json.
Open-toolchain workaround on the scratch copy only: tp_engine.c gets a memcpy declaration (no string.h there).
"""
import argparse, json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENTRY = HERE / "entry"

def sh(cmd, cwd, env):
    return subprocess.run(cmd, cwd=cwd, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

def patch_wifi(app, ap=False):
    toml = app / "fm1.toml"
    t = toml.read_text()
    t += '\nwifi = true\nwifi_stack = "own"\n' + ('wifi_ap = true\n' if ap else '')
    toml.write_text(t)
    h = app / "app.h"
    s = h.read_text()
    if "OBJ_WIFI" not in s:
        s = re.sub(r"(enum \{[^}]*?)OBJ_NOBJ", r"\1OBJ_WIFI, OBJ_NOBJ", s, count=1)
        h.write_text(s)

def patch_entry(app, pin_len, pin_hex, restart=False):
    for f in ("m83_entry.h", "m83_entry.c", "m83_entry_dev.c"):
        shutil.copy(ENTRY / f, app / f)
    c = (app / "app.c").read_text()
    pb = ", ".join("0x" + pin_hex[i:i + 2] for i in range(0, 64, 2))
    inc = (f"#define M83_PIN_LEN {pin_len}u\n#define M83_PIN_BYTES {pb}\n#include \"m83_entry_dev.c\"\n"
           "static volatile uint16_t m83_req;\n")
    hook = "    m83_entry_poll();\n    if (m83_req) m83_entry_start(m83_req);\n"
    if restart:
        hook += "    if (m83_req == 1) plat_restart();\n"
    c, n = re.subn(r"(\nvoid app_frame\(void\)\n\{\n)", "\n" + inc + r"\1" + hook, c, count=1)
    assert n == 1, "app_frame not found"
    (app / "app.c").write_text(c)
    if restart:
        h = app / "app.h"
        h.write_text(h.read_text() + "\n#define APP_RESTART 1\n")

def parse(log, app):
    out = {}
    m = re.search(r"image (\d+) B; SRAM (\d+) B of (\d+): RAM code (\d+) B, \.data\+\.bss (\d+) B, pool (\d+) B; free (\d+) B", log)
    if m:
        k = ["image", "sram_used", "sram_total", "ram_code", "data_bss", "pool", "free"]
        out.update(dict(zip(k, map(int, m.groups()))))
    sj = list(app.glob("build/sizes.json"))
    if sj:
        out["sizes"] = json.loads(sj[0].read_text())
    out["checks_failed"] = "FAIL" in log
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tp", type=Path, required=True)
    ap.add_argument("--toolchain", type=Path, default=os.environ.get("FM1B_OPEN_TC"))
    ap.add_argument("--work", type=Path, default=Path("scratch/m83/work"))
    ap.add_argument("--pin-len", type=int, default=94312, help="the flasher image length to pin (write build)")
    ap.add_argument("--pin-sha256", default="00" * 32, help="its SHA-256 (hex); only 32 constant bytes, size is the same")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    if not a.toolchain:
        sys.exit("set --toolchain or FM1B_OPEN_TC (the pi32v2-llvm bin/)")
    work = a.work.resolve()
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    sdk = work / "fakesdk" / "cpu" / "wl82" / "tools"
    (sdk / "cfg").mkdir(parents=True)
    for f in ("uboot.boot", "cfg_tool.bin", "cfg/eq_cfg_hw.bin"):
        (sdk / f).write_bytes(bytes(4096))
    tree = work / "tp"
    shutil.copytree(a.tp.resolve(), tree, symlinks=True, ignore=shutil.ignore_patterns("build", ".git"))
    eng = tree / "src" / "tp_engine.c"
    eng.write_text("extern void *memcpy(void *, const void *, __SIZE_TYPE__);\n" + eng.read_text())
    py = tree / "base" / ".venv" / "bin" / "python"
    env = dict(os.environ, FM1B_TOOLCHAIN="open", FM1B_OPEN_TC=str(a.toolchain), AC79_SDK=str(work / "fakesdk"))

    def mk(name, src, tweak=None):
        d = tree / name
        shutil.copytree(tree / src, d, ignore=shutil.ignore_patterns("build", "web"))
        if tweak:
            tweak(d)
        return d

    tmpl = tree / "base" / "examples" / "ble_own"
    ent = lambda d: patch_entry(d, a.pin_len, a.pin_sha256)
    variants = [
        ("sleep3", "firmware", None),
        ("sleep3+wifi", "firmware", patch_wifi),
        ("sleep3+wifi+ap", "firmware", lambda d: patch_wifi(d, ap=True)),
        ("sleep3+wifi+entry", "firmware", lambda d: (patch_wifi(d), ent(d))),
        ("sleep3+wifi+entry+restart", "firmware", lambda d: (patch_wifi(d), patch_entry(d, a.pin_len, a.pin_sha256, True))),
        ("sleep3+entry-nowifi", "firmware", ent),
    ]
    results = {}
    only = set(filter(None, a.only.split(",")))
    for name, src, tweak in variants:
        if only and name not in only:
            continue
        d = mk("v-" + name.replace("+", "_"), src, tweak)
        p = sh([str(py), "-I", "base/tools/build.py", d.name], tree, env)
        results[name] = parse(p.stdout, d)
        (work / f"{name}.log").write_text(p.stdout)
        print(name, results[name].get("image"), results[name].get("data_bss"), flush=True)
    # the template (examples/ble_own)
    for name, tweak in (("template", None), ("template+wifi", patch_wifi), ("template+wifi+entry", lambda d: (patch_wifi(d), ent(d)))):
        if only and name not in only:
            continue
        d = tree / ("v-" + name.replace("+", "_"))
        shutil.copytree(tmpl, d, ignore=shutil.ignore_patterns("build", "web", "site", "tests"))
        if tweak:
            tweak(d)
        p = sh([str(py), "-I", "base/tools/build.py", d.name], tree, env)
        results[name] = parse(p.stdout, d)
        (work / f"{name}.log").write_text(p.stdout)
        print(name, results[name].get("image"), results[name].get("data_bss"), flush=True)
    (work / "results.json").write_text(json.dumps(results, indent=1))

if __name__ == "__main__":
    main()
