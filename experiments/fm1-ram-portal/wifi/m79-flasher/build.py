"""Build the Wi-Fi flasher app (PI32v2), from the experiment root. Never launches anything.

    python3 -B wifi/m79-flasher/build.py            dry run: reads flash, reports, writes nothing
    python3 -B wifi/m79-flasher/build.py --write    real writes to [0x4000, 0x93000)
    python3 -B wifi/m79-flasher/build.py --check    offline: stage and patch only, no toolchain
    add --hub to either mode for the Firmware Hub picker page (flasher-<mode>-hub.app)

The mode is compiled in (mode.dry.rs or mode.write.rs becomes mode.rs). The output name says
which one it is. It is the phase35 Wi-Fi overlay with its receiver swapped for the flasher's.
"""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path("wifi/m79-flasher")
sys.path.insert(0, str(HERE.resolve()))
sys.path.insert(0, str(Path("wifi/phase3").resolve()))
import hub_page  # noqa: E402
import page  # noqa: E402
import size  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


phase35 = load("phase35_build", "wifi/phase35/build.py")


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"unexpected source at {old[:40]!r}")
    return text.replace(old, new)


def overlay(root, write, hub=False):
    """phase35's Wi-Fi/QR/HTTP overlay, then the flasher on top of it."""
    phase35.overlay(root)
    wifi = root / "apps/wifi"
    # phase35's receiver stays for its header parser; the flasher's takes its name.
    shutil.copyfile("wifi/phase35/receiver.rs", wifi / "probe_receiver.rs")
    for src, dest in [(HERE / "engine.rs", "install.rs"), ("wifi/phase3/upload.rs", "upload.rs"),
                      (HERE / "guard.rs", "guard.rs"), (HERE / "config.rs", "config.rs"),
                      (HERE / "session_key.rs", "session_key.rs"), (HERE / "device.rs", "device.rs"),
                      (HERE / "receiver.rs", "receiver.rs"),
                      (HERE / ("mode.write.rs" if write else "mode.dry.rs"), "mode.rs")]:
        shutil.copyfile(src, wifi / dest)
    (wifi / "index.html").write_text(hub_page.hub_page(write) if hub else page.page(write))
    main = wifi / "main.rs"
    main.write_text(once(main.read_text(), "mod receiver;", """#[allow(dead_code)]
mod probe_receiver;
mod install;
mod upload;
mod guard;
mod config;
mod session_key;
mod device;
mod mode;
mod receiver;"""))
    code = main.read_text()
    # Config: a valid record in the slot's last sector wins; else the values launch.py patched.
    code = once(code, "fn load_config(name:&mut [u8;33],key:&mut [u8;64]){",
                "fn load_config(name:&mut [u8;33],key:&mut [u8;64]){\n    if device::stored_config(name,key){return}")
    # Session key: patched by launch.py when present, else made here from the chip RNG.
    code = once(code, 'let why=if why.is_none() && access()==*b"00000000" {Some("No session key")} else {why};',
                'let why=if why.is_none() && !ensure_key() {Some("No session key")} else {why};')
    code += """
fn ensure_key()->bool{
    if access()!=*b"00000000" {return true}
    let mut k=[0u8;8];
    if !session_key::fill(bsp::fm1_ble::rng32,&mut k){return false}
    for (i,b) in k.iter().enumerate(){
        unsafe{core::ptr::addr_of_mut!(ACCESS).cast::<u8>().add(16+i).write_volatile(*b)}
    }
    true
}
"""
    main.write_text(code)


STUB_KIT = """#![no_std]
pub mod platform {
    use core::ffi::c_void;
    pub fn flash_jedec() -> u32 { 0 }
    pub fn flash_capacity() -> u32 { 0 }
    pub fn flash_erase(_: *mut c_void, _: u32, _: u32) -> bool { false }
    pub fn program(_: u32, _: &[u8]) -> bool { false }
    pub fn read(_: u32, _: &mut [u8]) -> bool { false }
}
"""


def typecheck(wifi, scratch):
    """Type-check the flasher's own modules as no_std, against a stub of the kit's flash calls.
    It proves the pieces fit together in the device configuration. It is not a PI32v2 build."""
    scratch.mkdir()
    (scratch / "kit.rs").write_text(STUB_KIT)
    subprocess.run(["rustc", "--edition=2024", "--crate-type=lib", "--crate-name=kit",
                    "--emit=metadata", "--out-dir", scratch, scratch / "kit.rs"], check=True)
    for name in ("install.rs", "upload.rs", "probe_receiver.rs", "guard.rs", "device.rs",
                 "mode.rs", "receiver.rs", "config.rs", "session_key.rs"):
        shutil.copyfile(wifi / name, scratch / name)
    shutil.copyfile("wifi/phase2/wire.rs", scratch / "wire.rs")
    (scratch / "check.rs").write_text("""#![no_std]
#![allow(dead_code)]
mod wire;
mod probe_receiver;
mod install;
mod upload;
mod guard;
mod config;
mod session_key;
mod device;
mod mode;
mod receiver;
pub static RX: receiver::Receiver = receiver::Receiver::new();
""")
    subprocess.run(["rustc", "--edition=2024", "--crate-type=lib", "--emit=metadata", "--out-dir",
                    scratch, "--extern", f"kit={scratch / 'libkit.rmeta'}", scratch / "check.rs"],
                   check=True)


def verify(root, llvm, write):
    build = root / "build/fm1"
    app = (build / "wifi.app").read_bytes()
    for marker in (b"FM1-LINK-SESSION00000000", b"No session key", b"POST /check ", b"/sector/",
                   b'"dry":false' if write else b'"dry":true'):
        if marker not in app:
            raise ValueError(f"missing linked data {marker}")
    elf = build / "wifi.elf"
    symbols = subprocess.check_output([llvm / "bin/llvm-readelf", "-sW", elf], text=True)
    for pieces in [("Flasher", "start"), ("Flasher", "finish"), (" SERVER",)]:
        row = next((line for line in symbols.splitlines()
                    if all(p in line for p in pieces) and " UND " not in line
                    and int(line.split()[2]) > 0), None)
        if not row:
            raise ValueError(f"missing linked symbol {pieces}")
        print(row)


def main():
    write = "--write" in sys.argv
    hub = "--hub" in sys.argv
    if "--check" in sys.argv:
        Path("scratch").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir="scratch") as tmp:
            for flag in (False, True):
                root = Path(tmp) / f"tree-{int(flag)}"
                size.stage(root)
                overlay(root, flag, hub)
                text = (root / "apps/wifi/mode.rs").read_text()
                assert f"pub const WRITE: bool = {str(flag).lower()};" in text
                typecheck(root / "apps/wifi", Path(tmp) / f"check-{int(flag)}")
        print("overlay applies and type-checks (no_std host, stub kit) in both modes; not a PI32v2 build")
        return
    llvm = Path(os.environ["TOOLCHAIN"]).resolve()
    rust = Path(os.environ["PI32V2_RUST"]).resolve()
    vendor = rust / "lib/rustlib/src/rust/library/vendor"
    if not vendor.is_dir():
        raise ValueError("missing Rust vendor directory")
    for tool in [llvm / "bin/clang", llvm / "bin/ld.lld", rust / "bin/rustc", "cargo"]:
        subprocess.run([tool, "--version"], check=True)
    Path("scratch").mkdir(exist_ok=True)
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
        overlay(root, write, hub)
        size.measure(root, llvm, rust, False)
        verify(root, llvm, write)
        out = Path("scratch/m79-flasher") / f"flasher-{'write' if write else 'dry'}{'-hub' if hub else ''}.app"
        out.parent.mkdir(exist_ok=True)
        shutil.copyfile(root / "build/fm1/wifi.app", out)
        import hashlib
        print("built", out, out.stat().st_size, "bytes, sha256",
              hashlib.sha256(out.read_bytes()).hexdigest(), "(never commit)")
        if out.stat().st_size > 0x1F000:
            raise ValueError("app exceeds 0x1F000: it would reach the config sector")
        print("to run: copy it to wifi/phase2/recovery.app, then wifi/phase2/launch.py (see README)")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Not built: {error}")
