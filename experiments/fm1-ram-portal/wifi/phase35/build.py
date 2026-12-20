"""Paired offline PI32v2 links. Never launch either output."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

PHASE = Path("wifi/phase35")
sys.path.insert(0, str(Path("wifi/phase3").resolve()))
import size


def replace(text, start, end, new):
    if text.count(start) != 1:
        raise ValueError(f"unexpected Backup source at {start}")
    first = text.index(start)
    return text[:first] + new + text[text.index(end, first + len(start)):]


def overlay(root):
    wifi = root / "apps/wifi"
    for name in ("receiver.rs", "http.rs", "index.html", "peer_fin.rs", "progress.rs", "status.rs",
                 "tcp_stats.rs"):
        shutil.copyfile(PHASE / name, wifi / name)
    with (wifi / "tcp.rs").open("a") as tcp:
        tcp.write('\ninclude!("peer_fin.rs");\ninclude!("tcp_stats.rs");\n')
    with (wifi / "screens.rs").open("a") as screens:
        screens.write('\ninclude!("status.rs");\n')
    main = wifi / "main.rs"
    code = main.read_text().replace("mod raw;", """mod receiver;
#[unsafe(no_mangle)]
static SERVER: Global<http::Server> = Global::new(http::Server::new());""")
    test = "let why=test(&mut self.radio,self.canvas,ssid,until_zero(&self.s.typed),&mut r);"
    if code.count(test) != 1:
        raise ValueError("unexpected Backup source at test call")
    code = code.replace(test, test + """
        let why=if why.is_none() && access()==*b"00000000" {Some("No session key")} else {why};""")
    code = replace(code, " || !self.radio.bind_probe()", " {", "")
    code = code.replace('why.or(Some("UDP failed"))', "why")
    code = replace(code, "let mut requests=", "let key=access();",
                   "let server=unsafe{SERVER.get()};\n        ")
    code = code.replace("let mut done=false;", "let mut display=http::Display::default();\n        let mut tx:Option<http::TxDetail>=None;\n        let mut base=http::Counters::default();\n        let mut base_conn=0u32;")
    code = replace(code, ",&mut |seg,src,port,p|", "tcp.poll(",
                   """);
            http::poll(tcp,&mut self.radio.segments(),server,buf,&key,ms);
            """)
    code = replace(code, "if !done && session.next", "hal_delay_us(500)", """
            if let Some(p)=display.sample(server,ms) {
                let t0=self.radio.now_ms();
                screens::upload(self.canvas,ip,Some(p),false,false);
                self.send_all();
                display.note_stall(t0,self.radio.now_ms());
            }
            if let Some(p)=server.progress {
                if p.conn()!=base_conn {
                    base_conn=p.conn();
                    display.stall=0;
                    base=tcp.counters();
                }
                if let Some((iss,una,max,len,fin,fin_seq))=tcp.tx_raw(p.slot(),p.conn()) {
                    tx=Some(http::tx_view(iss,una,max,len,fin,fin_seq));
                }
            }
            """)
    code = replace(code, 'log!("chunks ', "\n    }\n}", """
        let last=server.progress;
        let ip=tcp.ip;
        let counters=tcp.counters().since(base);
        let lost=self.radio.lost();
        let summary=http::Summary{
            progress:last,counters,
            tx,stall_ms:display.stall,
            end:if lost {http::End::WifiLost} else {http::End::Rec}};
        let line=summary.log_line();
        log!(core::str::from_utf8(line.text()).unwrap_or("?"));
        *server=http::Server::new();
        tcp.forget_all();
        self.radio.off();
        screens::upload(self.canvas,ip,last,true,lost);
        screens::summary(self.canvas,&summary);
        self.send_all();
        loop { self.wait_press(); if self.pressed(REC) { break; } }""")
    main.write_text(code.replace("use kit::log::Hex;", "").replace("DIM, GREEN,", "DIM,"))
    net = wifi / "net.rs"
    code = replace(net.read_text(), ",\n        mdns: &mut dyn FnMut", ") {", "")
    start = code.rindex("            if len >=", 0, code.index("dst, 37111, payload"))
    net.write_text(code[:start] + code[code.index("            on_data(s, tx, f);", start):])


def verify(root, llvm):
    build = root / "build/fm1"
    app = (build / "wifi.app").read_bytes()
    for marker in (b'FM1-LINK-SESSION00000000', b'No session key', b'tcp in=', b'end WiFi lost', b'reply acked ', b'result OK', b'result FAIL ', b'X-FM1-CRC32: ', b'Radio off ', b'POST /probe HTTP/1.1\r',
                   b'{"bytes":', b',"crc32":"'):
        if marker not in app:
            raise ValueError(f"missing linked data {marker}")
    symbols = subprocess.check_output([llvm / "bin/llvm-readelf", "-sW", build / "wifi.elf"],
                                      text=True)
    sections = subprocess.check_output([llvm / "bin/llvm-readelf", "-SW", build / "wifi.elf"],
                                       text=True)
    if ".dma " not in sections:
        raise ValueError("missing DMA section")
    for pieces in [("receiver", "Receiver", "start"), ("receiver", "Receiver", "finish"),
                   (" SERVER",)]:
        row = next((line for line in symbols.splitlines()
                    if all(p in line for p in pieces) and " UND " not in line
                    and int(line.split()[2]) > 0), None)
        if not row:
            raise ValueError(f"missing linked symbol {pieces}")
        print(row)


def main():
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
        base, full = home / "backup", home / "probe"
        size.stage(base)
        shutil.copytree(base, full)
        overlay(full)
        # Both have one index.html. Verify the new dispatch separately.
        before = size.measure(base, llvm, rust, False)
        after = size.measure(full, llvm, rust, False)
        verify(full, llvm)
        if "--keep" in sys.argv:
            out = Path("scratch/m70/recovery.app")
            out.parent.mkdir(exist_ok=True)
            shutil.copyfile(full / "build/fm1/wifi.app", out)
            print("kept", out, out.stat().st_size, "bytes (never commit)")
        print("probe minus backup", {k: after[k]-v for k, v in before.items()})


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Fit unproven: {error}")
