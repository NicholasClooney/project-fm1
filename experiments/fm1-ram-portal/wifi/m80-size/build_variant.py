"""Size variants of the Wi-Fi flasher (M80). From the experiment root. Never launches anything.

    python3 -B wifi/m80-size/build_variant.py --opt NAME[,NAME] [--write] [--keep]

Builds the m79 flasher with the named variants applied to the staged tree and writes the
app, ELF and link map under scratch/m80/<variants>-<mode>/. Without --opt it is the default
build, byte-identical to wifi/m79-flasher/build.py. Nothing under wifi/ is modified.
"""
import contextlib
import hashlib
import io
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path("wifi/m80-size").resolve()))
import variants  # noqa: E402

spec = importlib.util.spec_from_file_location("m79_build", "wifi/m79-flasher/build.py")
m79 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m79)
size = m79.size


def build(names, write, outdir):
    llvm = Path(os.environ["TOOLCHAIN"]).resolve()
    rust = Path(os.environ["PI32V2_RUST"]).resolve()
    vendor = rust / "lib/rustlib/src/rust/library/vendor"
    Path("scratch").mkdir(exist_ok=True)
    outdir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir="scratch") as tmp:
        home = Path(tmp).resolve()
        os.environ["CARGO_HOME"] = str(home)
        (home / "config.toml").write_text(f"""[source.crates-io]
replace-with = "vendored-sources"
[source.vendored-sources]
directory = {json.dumps(str(vendor))}
[net]
offline = true
""")
        root = home / "flasher"
        size.stage(root)
        m79.overlay(root, write)
        env = variants.apply(root, names, write)
        if os.environ.get("M80_KEEP_TREE"):
            shutil.copytree(root, outdir / "tree", ignore=shutil.ignore_patterns("build"), dirs_exist_ok=True)
        # size.measure runs make with RUST_OPT=z and checks the .text size; mirror it with env overrides.
        result = measure(root, llvm, rust, env)
        build_dir = root / "build/fm1"
        for f in ("wifi.app", "wifi.elf", "wifi.map"):
            shutil.copyfile(build_dir / f, outdir / f)
        app = (outdir / "wifi.app").read_bytes()
        result.update(sha256=hashlib.sha256(app).hexdigest(), variants=names, write=write)
        (outdir / "result.json").write_text(json.dumps(result, indent=1))
        return result


def measure(root, llvm, rust, env_over):
    env = dict(os.environ, TOOLCHAIN=str(llvm), PI32V2_RUST=str(rust),
               CARGO_NET_OFFLINE="true", WIFI_TEST="", RUST_OPT="z")
    margs = [f"{k[5:]}={v}" for k, v in env_over.items() if k.startswith("make:")]
    env.update({k: v for k, v in env_over.items() if not k.startswith("make:")})
    subprocess.run(["make", *margs, "build/fm1/wifi.app"], cwd=root, env=env, check=True,
                   stdout=subprocess.DEVNULL)
    build_dir = root / "build/fm1"
    app = (build_dir / "wifi.app").read_bytes()
    if app[-8:-4] != b"APP1":
        raise ValueError("missing APP1 trailer")
    table = subprocess.check_output([llvm / "bin/llvm-readelf", "-SW", build_dir / "wifi.elf"], text=True)
    with contextlib.redirect_stdout(io.StringIO()):
        free = size.sections(table, len(app) - 8)
    secs = {}
    for line in table.splitlines():
        f = line.partition("]")[2].split()
        if len(f) >= 7 and "A" in f[6]:
            secs[f[0]] = int(f[4], 16)
    syms = subprocess.check_output([llvm / "bin/llvm-readelf", "-sW", build_dir / "wifi.elf"], text=True)
    server = next((int(l.split()[2]) for l in syms.splitlines() if l.endswith(" SERVER")), 0)
    return dict(slot_free=free["slot_free"], app=len(app), text=secs.get(".text"), bss=secs.get(".bss"), stacks=secs.get(".stacks"),
                dma=secs.get(".dma"), server=server)


def main():
    args = sys.argv[1:]
    write = "--write" in args
    names = []
    if "--opt" in args:
        names = [n for n in args[args.index("--opt") + 1].split(",") if n]
    label = ("+".join(names) or "default") + ("-write" if write else "-dry")
    result = build(names, write, Path("scratch/m80") / label)
    print(label, json.dumps(result))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Not built: {error}")
