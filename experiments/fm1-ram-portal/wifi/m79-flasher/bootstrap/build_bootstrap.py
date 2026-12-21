"""Build the flasher with a bootstrap device page instead of the full one (M82). From the experiment root.

    python3 -B wifi/m79-flasher/bootstrap/build_bootstrap.py [--write] [--hub] [--url URL] [--out DIR]

Same app as wifi/m79-flasher/build.py except index.html: the device serves a tiny page that loads
the UI bundle from URL with a pinned SHA-256. --hub wraps the Firmware Hub picker page (hub_page.py). Writes the app and the bundle to
scratch/m82-bootstrap/<mode>/ (gitignored). Publish the bundle at URL, byte for byte, before use.
The default build is untouched. Never launches anything.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path("wifi/m79-flasher/bootstrap").resolve()))
import bundle  # noqa: E402

sys.path.insert(0, str(Path("wifi/m79-flasher").resolve()))
import hub_page  # noqa: E402

spec = importlib.util.spec_from_file_location("m79_build", "wifi/m79-flasher/build.py")
m79 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m79)

DEFAULT_URL = "https://theclooneycollection.github.io/project-fm1/flasher-ui-{mode}.js"


def full_page(write, hub):
    return hub_page.hub_page(write) if hub else m79.page.page(write)


def staged_page(write, url, hub=False):
    return bundle.make(full_page(write, hub), url.format(mode="write" if write else "dry"))


def build(write, url, outdir, hub=False):
    llvm = Path(os.environ["TOOLCHAIN"]).resolve()
    rust = Path(os.environ["PI32V2_RUST"]).resolve()
    vendor = rust / "lib/rustlib/src/rust/library/vendor"
    boot, ui = staged_page(write, url, hub)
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
        m79.size.stage(root)
        m79.overlay(root, write, hub)
        page = root / "apps/wifi/index.html"
        assert page.read_text() == full_page(write, hub)
        page.write_text(boot)
        m79.size.measure(root, llvm, rust, False)
        m79.verify(root, llvm, write)
        app = (root / "build/fm1/wifi.app").read_bytes()
        outdir.mkdir(parents=True, exist_ok=True)
        for f in ("wifi.elf", "wifi.map"):
            (outdir / f).write_bytes((root / "build/fm1" / f).read_bytes())
    if len(app) > 0x1F000:
        raise ValueError("app exceeds 0x1F000: it would reach the config sector")
    (outdir / "flasher.app").write_bytes(app)
    (outdir / "index.html").write_text(boot)
    (outdir / "ui.js").write_bytes(ui)
    return dict(app=len(app), app_sha256=hashlib.sha256(app).hexdigest(), page_bytes=len(boot.encode()),
                full_page_bytes=len(full_page(write, hub).encode()), bundle_bytes=len(ui),
                integrity=bundle.sri(ui), url=url.format(mode="write" if write else "dry"))


def main():
    args = sys.argv[1:]
    write = "--write" in args
    url = args[args.index("--url") + 1] if "--url" in args else DEFAULT_URL
    hub = "--hub" in args
    mode = ("write" if write else "dry") + ("-hub" if hub else "")
    out = Path(args[args.index("--out") + 1]) if "--out" in args else Path("scratch/m82-bootstrap") / mode
    print(mode, json.dumps(build(write, url, out, hub), indent=1))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Not built: {error}")
