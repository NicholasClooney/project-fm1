"""Build the keep variant of the Wi-Fi flasher (M81), from the experiment root. Never launches anything.

    python3 -B wifi/m79-flasher/build_keep.py [--write] [--placements PATH]   build (PI32v2) and seal
    python3 -B wifi/m79-flasher/build_keep.py --check                         offline: overlay + type check

The keep variant is the m79 flasher plus: the package SHA-256, the placement lookup (refuse a
version with no placement unless the request says `X-FM1-Keep: lose`), the self-write into the
placed slot after the last sector, and the USB MIDI reinstall request. It is made as a diff on the
m79 overlay: `guard.keep.rs`, `receiver.keep.rs`, `keep.rs`, `keep_env.rs` and the generated
`keep_table.rs` are added, main.rs and start.S get a few patched lines. The default build
(`build.py`) is untouched and still reproduces its SHA-256. Output: `scratch/m81-flasher/`.
"""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, "wifi/m79-flasher")
sys.path.insert(0, "wifi/m80-size")
import build as base  # noqa: E402  (m79 build.py: stage, overlay, typecheck, verify)
import keep_seal  # noqa: E402
import keep_table  # noqa: E402
import variants  # noqa: E402  (m80: server_bss moves SERVER to .bss so no mutable state is in the file)

HERE = base.HERE
PLACEMENTS = "recovery/hub/report/placements.json"
OUT = Path("scratch/m81-flasher")


def keep_overlay(root, write, table_json, variant="unpacked"):
    wifi = root / "apps/wifi"
    base.overlay(root, write)
    for src, dest in [("guard.keep.rs", "guard.rs"), ("receiver.keep.rs", "receiver.rs"),
                      ("keep.rs", "keep.rs"), ("keep_env.rs", "keep_env.rs")]:
        shutil.copyfile(HERE / src, wifi / dest)
    (wifi / "keep_table.rs").write_text(keep_table.generate(keep_table.load(table_json), variant))
    main = wifi / "main.rs"
    code = main.read_text()
    code = base.once(code, "mod mode;\n", "mod mode;\nmod keep;\nmod keep_env;\nmod keep_table;\n")
    code = base.once(code, "if device::stored_config(name,key){return}", "if keep_env::stored_config(name,key){return}")
    code = base.once(code, "    fn run(&mut self) {\n", """    fn run(&mut self) {
        if let Some((ok,why))=keep_env::reinstall(){
            let bar:&[u8]=if ok {b"Reinstalled"} else {b"Not reinstalled"};
            self.show_result(b"FLASHER",Some(why),&Joined::default(),bar,if ok {kit::canvas::GREEN} else {kit::canvas::RED},b"REC exit");
            return
        }
""")
    main.write_text(code)
    variants.server_bss(root, write)


def typecheck(root, scratch):
    """The keep modules as no_std, with the stub kit (as build.py's typecheck, plus keep)."""
    wifi = root / "apps/wifi"
    scratch.mkdir()
    (scratch / "kit.rs").write_text(base.STUB_KIT)
    subprocess.run(["rustc", "--edition=2024", "--crate-type=lib", "--crate-name=kit", "--emit=metadata",
                    "--out-dir", scratch, scratch / "kit.rs"], check=True)
    for name in ("install.rs", "upload.rs", "probe_receiver.rs", "guard.rs", "device.rs", "mode.rs",
                 "receiver.rs", "config.rs", "session_key.rs", "keep.rs", "keep_table.rs"):
        shutil.copyfile(wifi / name, scratch / name)
    shutil.copyfile("wifi/phase2/wire.rs", scratch / "wire.rs")
    # keep_env needs the crate root's CONFIG and ACCESS; give the check root the same names.
    shutil.copyfile(wifi / "keep_env.rs", scratch / "keep_env.rs")
    (scratch / "check.rs").write_text("""#![no_std]
#![allow(dead_code)]
mod wire; mod probe_receiver; mod install; mod upload; mod guard; mod config; mod session_key;
mod device; mod mode; mod keep; mod keep_table; mod keep_env; mod receiver;
pub static mut CONFIG: [u8; 113] = [0; 113];
pub static mut ACCESS: [u8; 24] = [0; 24];
pub static RX: receiver::Receiver = receiver::Receiver::new();
""")
    (scratch / "kit.rs").write_text(base.STUB_KIT)
    subprocess.run(["rustc", "--edition=2024", "--crate-type=lib", "--emit=metadata", "--out-dir", scratch,
                    "--extern", f"kit={scratch / 'libkit.rmeta'}", scratch / "check.rs"], check=True)


def data_range(map_text):
    """(offset, length) of `.data` in the file, from the linker map: every `.data` input section
    is contiguous (the linker script places `*(.data .data.*)` as one block)."""
    base_at, rows = None, []
    for line in map_text.splitlines():
        f = line.split()
        if len(f) >= 5 and f[4] == ".text" and base_at is None:
            base_at = int(f[0], 16)
        if len(f) >= 5 and f[-1].endswith(")") and ":(.data" in f[-1] and f[0] != "<internal>":
            rows.append((int(f[0], 16), int(f[2], 16)))
    if not rows or base_at is None:
        raise ValueError("no .data in the map")
    start = min(a for a, _ in rows)
    end = max(a + n for a, n in rows)
    if sum(n for _, n in rows) != end - start:
        raise ValueError(".data inputs are not contiguous")
    return start - base_at, end - start


def roundtrip(sealed, data):
    """What the device does, offline: scramble `.data` as a run would, put it back from the file's
    FIXUP array, and the CRC-32 of the body is the seal again."""
    import random
    import zlib
    body = bytearray(sealed[:-8])
    off, n = data
    fix = bytes(body).index(b"FM1-FIXUP")
    assert int.from_bytes(body[fix + 16:fix + 20], "little") == off and int.from_bytes(body[fix + 20:fix + 24], "little") == n
    run = bytearray(body)
    for i in range(off, off + n):
        run[i] = random.randrange(256)
    assert zlib.crc32(run) != keep_seal.SEAL
    tag = bytes(body).index(keep_seal.TAG + bytes(16))
    assert bytes(body).count(keep_seal.TAG + bytes(16)) == 1, "the tag must be in the file once"
    assert off <= tag and tag + 32 <= off + n, "the request record is not inside .data"
    run[off:tag] = body[fix + 24:fix + 24 + tag - off]
    run[tag + 32:off + n] = body[fix + 24 + tag - off + 32:fix + 24 + n]
    run[tag:tag + 32] = body[tag:tag + 32]
    assert zlib.crc32(run) == keep_seal.SEAL, "FIXUP does not restore the image"


def main():
    write = "--write" in sys.argv
    placements = sys.argv[sys.argv.index("--placements") + 1] if "--placements" in sys.argv else PLACEMENTS
    Path("scratch").mkdir(exist_ok=True)
    if "--check" in sys.argv:
        with tempfile.TemporaryDirectory(dir="scratch") as tmp:
            for flag in (False, True):
                root = Path(tmp) / f"tree-{int(flag)}"
                base.size.stage(root)
                keep_overlay(root, flag, placements)
                typecheck(root, Path(tmp) / f"check-{int(flag)}")
        print("keep overlay applies and type-checks in both modes; not a PI32v2 build")
        return
    llvm = Path(os.environ["TOOLCHAIN"]).resolve()
    rust = Path(os.environ["PI32V2_RUST"]).resolve()
    vendor = rust / "lib/rustlib/src/rust/library/vendor"
    with tempfile.TemporaryDirectory(dir="scratch") as tmp:
        home = Path(tmp).resolve()
        os.environ["CARGO_HOME"] = str(home)
        (home / "config.toml").write_text(f"""[source.crates-io]
replace-with = "vendored-sources"
[source.vendored-sources]
directory = "{vendor}"
[net]
offline = true
""")
        root = home / "flasher"
        base.size.stage(root)
        keep_overlay(root, write, placements)
        base.size.measure(root, llvm, rust, False)
        base.verify(root, llvm, write)
        build = root / "build/fm1"
        data = data_range((build / "wifi.map").read_text())
        print(".data in the file: offset %#x, %d bytes" % data)
        sealed = keep_seal.seal((build / "wifi.app").read_bytes(), data)
        roundtrip(sealed, data)
        OUT.mkdir(parents=True, exist_ok=True)
        name = f"keep-unpacked-{'write' if write else 'dry'}"
        (OUT / f"{name}.app").write_bytes(sealed)
        shutil.copyfile(build / "wifi.elf", OUT / f"{name}.elf")
        shutil.copyfile(build / "wifi.map", OUT / f"{name}.map")
        print("built", OUT / f"{name}.app", len(sealed), "bytes, sha256", hashlib.sha256(sealed).hexdigest(), "(never commit)")
        if len(sealed) > 30 * 4096 - 128:
            raise ValueError("file does not fit the unpacked slot (30 sectors minus the config tail)")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Not built: {error}")
