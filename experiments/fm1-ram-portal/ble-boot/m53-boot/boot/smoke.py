"""Build the pinned interpreter from local source and check the audited M53 link."""
import hashlib
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

REV = "d9ba6277b2456485f03bf2db49cf8a7ac892d368"
ARCHIVE = Path("scratch/src.tgz")


def verify(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise SystemExit(f"Unexpected SHA-256 for {path}")


def smoke(out):
    verify(Path("scratch/m53/boot/raw"),
           "61495def4cf5fdcdcb6c174c4a811b4695a5176cd05d70c41f5c6bff5241e33c")
    verify(ARCHIVE, "923cf8f71d698d260d9d029e2ca3e2b16676abecf6f892b7dfceb307885b64b5")
    names = ("isa", "core", "soc")
    with tarfile.open(ARCHIVE) as src:
        for entry in src:
            parts = Path(entry.name).parts
            if (entry.isfile() and entry.name.endswith(".rs") and ".." not in parts
                    and parts[:2] == (f"fm1-emu-{REV}", "crates")
                    and parts[2] in {f"fm1-{name}" for name in names}
                    and parts[3] == "src"):
                target = out.joinpath(*parts[2:])
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(src.extractfile(entry).read())
    verify(out / "fm1-soc/src/machine.rs",
           "8d3aac4f338504292cd1d1cc745d5efa69de9a8526d4b4a34805f19dc0a3a2ab")
    rustc = ["rustc", "--edition", "2021", "-O", "-L", out, "--out-dir", out]
    deps = []
    for name in names:
        crate = f"fm1_{name}"
        # Rust 1.90 predates stabilization of the decoder's if-let match guards.
        env = os.environ.copy()
        flags = []
        if name == "core" and subprocess.check_output(["rustc", "-V"]).startswith(b"rustc 1.90."):
            env["RUSTC_BOOTSTRAP"] = crate
            flags = ["-Zcrate-attr=feature(if_let_guard)"]
        subprocess.run([*rustc, *flags, "--crate-type", "rlib", "--crate-name", crate,
                        out / f"fm1-{name}/src/lib.rs", *deps[-2:]], check=True, env=env)
        deps.extend(["--extern", f"{crate}={out}/lib{crate}.rlib"])
    subprocess.run([*rustc, "ble-boot/m53-boot/boot/smoke.rs", *deps[2:]], check=True)
    subprocess.run([out / "smoke"], check=True, env={}, timeout=120)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="scratch") as directory:
        smoke(Path(directory))
