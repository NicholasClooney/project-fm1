"""Run from the experiment root with host Rust and Python."""
from pathlib import Path
import subprocess
import sys
import tempfile
import zlib

PHASE = Path("rust-poc/phase35")


def run(*args):
    subprocess.run(args, check=True)


def main():
    pattern = bytes(range(256)) * 4096
    for count, expected in [(1, 0xd202ef8d), (4096, 0xa2912082), (204800, 0xfa8191cc),
                            (1048575, 0x04a8505f), (1048576, 0x04d0e435)]:
        if zlib.crc32(pattern[:count]) != expected:
            raise ValueError("CRC vector mismatch")
    Path("scratch").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir="scratch") as tmp:
        exe = Path(tmp).resolve() / "test"
        for source, edition in [(Path("rust-poc/phase2/tests.rs"), 2024),
                                (PHASE / "tests.rs", 2021), (PHASE / "host.rs", 2021)]:
            run("rustc", f"--edition={edition}", "--test", source, "-o", exe)
            run(exe, "--test-threads=1")
        run("rustc", "--edition=2024", "--test", "--cfg", "device_tcp",
            PHASE / "host.rs", "-o", exe)
        # A missing cfg-gated test must not silently pass as an empty suite.
        result = subprocess.run([exe, "--test-threads=1", "--format=pretty"],
                                stdout=subprocess.PIPE, text=True)
        print(result.stdout, end="")
        result.check_returncode()
        if "test device::fin_with_unread_ring ... ok" not in result.stdout.splitlines():
            raise RuntimeError("device TCP FIN regression did not run")
        host = exe.with_name("host")
        run("rustc", "--edition=2021", PHASE / "host.rs", "-o", host)
        run(sys.executable, "-B", PHASE / "browser.py", host)


if __name__ == "__main__":
    main()
