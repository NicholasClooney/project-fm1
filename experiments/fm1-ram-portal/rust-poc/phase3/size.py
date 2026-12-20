"""Build only, from the experiment directory. No target or transport required."""
import argparse
import io
import lzma
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

BASE = Path("rust-poc/backup")
PHASE = Path("rust-poc/phase3")
FILTER = dict(id=lzma.FILTER_LZMA1, preset=9 | lzma.PRESET_EXTREME,
              dict_size=1 << 20, lc=1, lp=1, pb=1)


def stage(root):
    # Read committed blobs only. Never traverse the local backup directory.
    prefix = subprocess.check_output(["git", "rev-parse", "--show-prefix"], text=True).strip()
    tree = f"HEAD:{prefix}{BASE}"
    paths = subprocess.check_output(["git", "ls-tree", "--full-tree", "-r", "--name-only", tree],
                                    text=True).splitlines()
    if "Makefile" not in paths:
        raise ValueError("empty source tree")
    paths = [name for name in paths if Path(name).name.lower() != "wifi.txt"]
    requests = "".join(f"{tree}/{name}\n" for name in paths)
    blobs = io.BytesIO(subprocess.check_output(["git", "cat-file", "--batch"],
                                               input=requests.encode()))
    for name in paths:
        _, kind, size = blobs.readline().split()
        if kind != b"blob":
            raise ValueError(name)
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(blobs.read(int(size)))
        blobs.read(1)


def overlay(root):
    wifi = root / "apps/wifi"
    for src, dest in [("core.rs", "install.rs"), ("upload.rs", "upload.rs"),
                      ("index.html", "install.html"), ("size_probe.rs", "size_probe.rs")]:
        shutil.copyfile(PHASE / src, wifi / dest)
    main = wifi / "main.rs"
    code = main.read_text()
    marker = "http::poll(tcp,"
    if code.count(marker) != 1:
        raise ValueError("unexpected Backup poll site")
    main.write_text(code.replace(marker, """let n = tcp.peek(0, 0, buf);
            if n > 0 {
                size_probe::probe_upload(unsafe { PROBE_SESSION.get() }, buf, n, &key);
            }
            http::poll(tcp,""") + """
mod install;
mod upload;
mod size_probe;
#[unsafe(no_mangle)]
static PROBE_SESSION: Global<upload::Session> = Global::new(upload::Session::new());
""")


def sizes(app):
    packed = lzma.compress(app, format=lzma.FORMAT_RAW, filters=[FILTER])
    if lzma.decompress(packed, format=lzma.FORMAT_RAW, filters=[FILTER]) != app:
        raise ValueError("compression round trip")
    return dict(app=len(app), app4k=(len(app)+4095) & -4096,
                lzma=len(packed), lzma4k=(len(packed)+4095) & -4096)


def sections(table, payload):
    free = {"slot": 0x4f000, "low": 0x9800}
    seen = {}
    for line in table.splitlines():
        fields = line.partition("]")[2].split()
        if len(fields) < 7 or "A" not in fields[6]:
            continue
        name = fields[0]
        addr, size = int(fields[2], 16), int(fields[4], 16)
        print(name, hex(addr), size)
        region, base, limit = (("low", 0x1c16800, 0x1c20000) if name == ".dma"
                               else ("slot", 0x1c30000, 0x1c7f000))
        if not base <= addr <= addr + size <= limit:
            raise ValueError(f"{name} out of range")
        free[region] = min(free[region], limit - addr - size)
        seen[name] = size
    if seen.get(".text") != payload or seen.get(".stacks") != 17408 or ".bss" not in seen:
        raise ValueError("unexpected link layout")
    return dict(bss=seen[".bss"], slot_free=free["slot"], low_free=free["low"])


def measure(root, llvm, rust, extra):
    env = dict(os.environ, TOOLCHAIN=str(llvm), PI32V2_RUST=str(rust),
               CARGO_NET_OFFLINE="true", WIFI_TEST="", RUST_OPT="z")
    subprocess.run(["make", "build/fm1/wifi.app"], cwd=root, env=env, check=True)
    build = root / "build/fm1"
    app = (build / "wifi.app").read_bytes()
    if app[-8:-4] != b"APP1":
        raise ValueError("missing APP1 trailer")
    def inspect(flag):
        return subprocess.check_output([llvm / "bin/llvm-readelf", flag, build / "wifi.elf"],
                                       text=True)
    result = sections(inspect("-SW"), len(app)-8)
    wifi = root / "apps/wifi"
    for page in (["index.html", "install.html"] if extra else ["index.html"]):
        if (wifi / page).read_bytes() not in app:
            raise ValueError(f"missing {page}")
    if extra:
        symbols = inspect("-sW")
        for symbol in ["probe_upload", "probe_erase", "probe_program", "probe_read", "PROBE_SESSION"]:
            row = next((s for s in symbols.splitlines() if s.endswith(" " + symbol)), "")
            if not row or " UND " in row:
                raise ValueError(f"missing {symbol}")
            print(row)
    result.update(sizes(app))
    print(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="offline host checks only")
    args = parser.parse_args()
    Path("scratch").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir="scratch") as tmp:
        base, full = Path(tmp)/"baseline", Path(tmp)/"overlay"
        stage(base)
        if args.check:
            subprocess.run(["make", "-n", "build/fm1/wifi.app"], cwd=base, check=True,
                           stdout=subprocess.DEVNULL)
            assert sizes(bytes(4097))["app4k"] == 8192
            print("Synthetic ELF section test (not target data)")
            table = """
[ 1] .text PROGBITS 01c30000 001000 000008 00 AX 0 0 4
[ 2] .bss NOBITS 01c30008 001008 000008 00 WA 0 0 8
[ 3] .stacks NOBITS 01c30010 001008 004400 00 WA 0 0 8
[ 4] .dma NOBITS 01c16800 001008 009800 00 WA 0 0 8"""
            assert sections(table, 8) == dict(slot_free=0x4abf0, low_free=0, bss=8)
            for modified in [table.replace("009800", "009801"),
                             table.replace("01c30010", "01c7f000")]:
                try:
                    sections(modified, 8)
                except ValueError:
                    continue
                raise ValueError("missed region overflow")
            overlay(base)
            wifi = base / "apps/wifi"
            (wifi / "check.rs").write_text("""#![no_std]
mod install;
mod upload;
mod size_probe;
pub static INIT: upload::Session = upload::Session::new();
""")
            subprocess.run(["rustc", "--edition=2024", "--crate-type=lib", "--emit=metadata",
                            "check.rs"], cwd=wifi, check=True)
            print("Host type check only. No PI32v2 measurement.")
            return
        llvm = Path(os.environ.get("TOOLCHAIN", BASE / "toolchain")).resolve()
        rust = Path(os.environ.get("PI32V2_RUST", BASE / "pi32v2-rust")).resolve()
        tools = [llvm / "bin" / t for t in ("clang", "ld.lld", "llvm-ar", "llvm-objcopy", "llvm-readelf")]
        tools.append(rust / "bin/rustc")
        missing = [str(t) for t in tools if not os.access(t, os.X_OK)]
        if missing:
            raise SystemExit("Unmeasured. Missing tools: " + ", ".join(missing))
        for tool in [tools[0], tools[1], tools[-1], "cargo"]:
            subprocess.run([tool, "--version"], check=True)
        shutil.copytree(base, full)
        before = measure(base, llvm, rust, False)
        overlay(full)
        after = measure(full, llvm, rust, True)
        print("overlay minus baseline", {k: after[k]-v for k, v in before.items()})


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Comparison unmeasured: {error}")
