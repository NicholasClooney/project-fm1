"""Offline checks, from the experiment root: python3 -B wifi/m79-flasher/check.py
Host tests (range guard, plan, whole upload through the real receiver and phase3 engine on a
raw flash model, interrupted writes), the generated pages (default and Hub picker), the Hub
package checks in Node, and the overlay type check. No device, no toolchain, no network.
The Hub picker's browser test is separate (needs Playwright): see hub_browser.py."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path("wifi/m79-flasher")


def run(*args):
    subprocess.run([str(a) for a in args], check=True)


def main():
    Path("scratch").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir="scratch") as tmp:
        exe = Path(tmp).resolve() / "tests"
        run("rustc", "--edition=2024", "--test", HERE / "tests.rs", "-o", exe)
        run(exe, "--test-threads=1")
        for script in ("page.py", "hub_page.py"):
            for flag in ([], ["--write"]):
                page = subprocess.check_output([sys.executable, "-B", HERE / script, *flag], text=True)
                if "dry===WRITE" not in page:
                    raise SystemExit("page lost its mode check")
                if shutil.which("node"):
                    js = Path(tmp) / "page.js"
                    js.write_text(page[page.index("<script>") + 8:page.index("</script>")])
                    run("node", "--check", js)
        if shutil.which("node"):
            run("node", HERE / "test_hub_core.js")
            run("node", HERE / "test_hub_placements.js")
        keep = Path(tmp).resolve() / "tests_keep"
        run("rustc", "--edition=2024", "--test", HERE / "tests_keep.rs", "-o", keep)
        run(keep, "--test-threads=1")
    run(sys.executable, "-B", "-m", "unittest", "discover", "-s", HERE, "-p", "test_*.py")
    run(sys.executable, "-B", HERE / "build.py", "--check")
    run(sys.executable, "-B", HERE / "build_keep.py", "--check")


if __name__ == "__main__":
    main()
