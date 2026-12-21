"""Variant registry for build_variant.py. Each variant edits the staged tree (never the repo) and may
return make overrides. A variant that removes a feature says so in its docstring ("breaks:").
Keys of the returned dict: plain keys go to the environment; keys starting with "make:" are
VAR=value arguments of make. Variants compose by being applied in order."""
import gzip
import re

VARIANTS = {}


def variant(fn):
    VARIANTS[fn.__name__.replace("_", "-")] = fn
    return fn


def apply(root, names, write):
    env = {}
    for n in names:
        if n not in VARIANTS:
            raise ValueError(f"unknown variant {n}: {sorted(VARIANTS)}")
        env.update(VARIANTS[n](root, write) or {})
    return env


def edit(path, old, new, count=1):
    text = path.read_text()
    if text.count(old) != count:
        raise ValueError(f"{path.name}: expected {count} of {old[:50]!r}, found {text.count(old)}")
    path.write_text(text.replace(old, new))


def wifi(root):
    return root / "apps/wifi"


# ---- link and compiler ----

@variant
def opt_s(root, write):
    """RUST_OPT=s instead of z (also drops the minsize inline hint)."""
    return {"RUST_OPT": "s"}


@variant
def opt_2(root, write):
    """RUST_OPT=2. Does not fit the slot (bss and stacks overflow): kept to show it."""
    return {"RUST_OPT": "2"}


APP_LINK = re.compile(r"--plugin-opt=O\d(?: (?!--relax)\S+)* --relax --gc-sections -T build/\$\(2\)/\$\(1\)/app\.ld")


def link_line(root, fn):
    mk = root / "Makefile"
    text = mk.read_text()
    m = APP_LINK.search(text)
    if not m or len(APP_LINK.findall(text)) != 1:
        raise ValueError("app link line not found once")
    mk.write_text(text[:m.start()] + fn(m.group(0)) + text[m.end():])


def link_flag(root, flag):
    link_line(root, lambda l: l.replace("--relax", f"{flag} --relax", 1))


def link_level(root, level):
    link_line(root, lambda l: re.sub(r"--plugin-opt=O\d", f"--plugin-opt=O{level}", l, 1))


@variant
def link_o1(root, write):
    """LTO codegen at plugin O1."""
    link_level(root, 1)


@variant
def icf(root, write):
    """ld.lld --icf=all (identical code folding)."""
    link_flag(root, "--icf=all")


@variant
def outliner(root, write):
    """-mllvm -enable-machine-outliner=always at link."""
    link_flag(root, "-mllvm -enable-machine-outliner=always")


@variant
def mergefunc(root, write):
    """-mllvm -enable-merge-functions at link."""
    link_flag(root, "-mllvm -enable-merge-functions")


def speed_to_size(root, names):
    for n in names:
        p = root / n if n.startswith("kit/") else root / "apps/wifi" / n
        t = p.read_text()
        p.write_text(t.replace("optimize(speed)", "optimize(size)"))


@variant
def size_attrs(root, write):
    """Every optimize(speed) in the app becomes optimize(size) (crypto, TCP, radio).
    breaks: nothing logically; slower PBKDF2/SHA-1 (join takes longer) and slower RF register sequences
    that the C kept at -O2 pace: radio timing risk, must be tested on a device."""
    speed_to_size(root, ["sha1hw.rs", "net.rs", "wifi_crypto.rs", "bsp/fm1_ble.rs", "tcp.rs", "bsp/fm1_ble_rf.rs",
                         "bsp/fm1_rf_cal.rs", "bsp/fm1_wifi.rs", "kit/canvas.rs", "kit/mem.rs", "kit/pixel.rs"])


def _per_file(stem, path):
    def fn(root, write):
        speed_to_size(root, [path])
    fn.__doc__ = f"optimize(speed) to size in {path} only."
    VARIANTS[f"size-attrs-{stem}"] = fn


for _stem, _path in [("net", "net.rs"), ("ble", "bsp/fm1_ble.rs"), ("rf", "bsp/fm1_ble_rf.rs"),
                     ("sha1hw", "sha1hw.rs"), ("wcrypto", "wifi_crypto.rs"), ("rfcal", "bsp/fm1_rf_cal.rs"),
                     ("wifi", "bsp/fm1_wifi.rs"), ("canvas", "kit/canvas.rs"), ("mem", "kit/mem.rs"),
                     ("pixel", "kit/pixel.rs")]:
    _per_file(_stem, _path)


@variant
def size_attrs_crypto(root, write):
    """optimize(speed) to size in the crypto only (sha1hw, wifi_crypto). breaks: slower key derivation at join."""
    speed_to_size(root, ["sha1hw.rs", "wifi_crypto.rs"])


@variant
def size_attrs_tcp(root, write):
    """optimize(speed) to size in tcp.rs only. breaks: slower TCP, upload throughput."""
    speed_to_size(root, ["tcp.rs"])


@variant
def link_o2(root, write):
    """LTO codegen at plugin O2 instead of O3."""
    link_level(root, 2)


@variant
def link_oz(root, write):
    """LTO codegen at plugin Oz."""
    link_level(root, "z")


@variant
def inline_0(root, write):
    """-inline-minsize-hint-threshold=0 at link (default 50)."""
    edit(root / "Makefile", "LINK += -mllvm -inline-minsize-hint-threshold=50",
         "LINK += -mllvm -inline-minsize-hint-threshold=0 -mllvm -inline-threshold=0")


@variant
def inline_150(root, write):
    """-inline-minsize-hint-threshold=150 at link (default 50)."""
    edit(root / "Makefile", "LINK += -mllvm -inline-minsize-hint-threshold=50",
         "LINK += -mllvm -inline-minsize-hint-threshold=150")


# ---- RAM layout ----

@variant
def server_bss(root, write):
    """SERVER (receiver, session, shadow) in .bss, initialised at run time. Same behaviour; no flash cost for
    its zeros (dry: also the 4 KiB 0xFF shadow). Costs a memset and a few stores in the app."""
    main = wifi(root) / "main.rs"
    edit(main, "static SERVER: Global<http::Server> = Global::new(http::Server::new());",
         "static SERVER: Global<core::mem::MaybeUninit<http::Server>> = Global::new(core::mem::MaybeUninit::uninit());")
    edit(main, "let server=unsafe{SERVER.get()};",
         "let server=unsafe{let p=SERVER.get().as_mut_ptr();fresh_server(p);&mut *p};")
    edit(main, "        *server=http::Server::new();\n", "        unsafe{fresh_server(server)};\n")
    # One out-of-line initialiser keeps the 5.6 KiB temporary out of run()'s stack frame.
    main.write_text(main.read_text() + """
#[inline(never)]
unsafe fn fresh_server(p:*mut http::Server){unsafe{p.write(http::Server::new())}}
""")


# ---- page ----

def minify_html(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if line:
            out.append(line)
    text = "\n".join(out)
    text = re.sub(r"\n(?=[}{])", "", text)  # CSS: keep rules, join lines before braces only
    return text


@variant
def page_min(root, write):
    """Page: strip indentation and blank lines (no JS rewriting, newlines stay for ASI)."""
    p = wifi(root) / "index.html"
    p.write_text(minify_html(p.read_text()))


@variant
def page_gz(root, write):
    """Page stored gzip (level 9, mtime 0) and served with Content-Encoding: gzip. Browsers inflate it.
    breaks: a client without gzip support (every browser has it; curl needs --compressed)."""
    p = wifi(root) / "index.html"
    p.write_bytes(gzip.compress(p.read_bytes(), 9, mtime=0))
    edit(wifi(root) / "http.rs", 'b"text/html; charset=utf-8\\r\\nContent-Length: "',
         'b"text/html; charset=utf-8\\r\\nContent-Encoding: gzip\\r\\nContent-Length: "')


# ---- features ----

@variant
def no_qr(root, write):
    """Portal screen shows the URL and key as text instead of the QR code.
    breaks: scan-to-open; the user types http://IP/#KEY into a browser."""
    edit(wifi(root) / "screens.rs", "let rows=crate::qr::encode(url.text());\n c.fill(0,0,240,200,WHITE);\n for (y,row) in rows.iter().enumerate(){\n  for x in 0..25{\n   if row&(1<<x)!=0{c.fill(45+x*6,25+y as i32*6,6,6,0);}\n  }\n }",
         "c.fill(0,0,240,200,WHITE);\n c.text(8,90,Face::Small,url.text(),0,8);")
    edit(wifi(root) / "main.rs", "mod qr;", "")


@variant
def no_log(root, write):
    """log! compiled out (the ring log in RAM stays readable from the crash handler's own writes only).
    breaks: the post-run log (tools/applog.py) and the status-line texts."""
    edit(root / "kit/log.rs", "        $( $crate::log::Arg::put($arg); )*\n        $crate::log::end_line();",
         "        $( let _ = &$arg; )*")


@variant
def no_diag(root, write):
    """Drop the end-of-session summary: its log line, screens::summary and the TCP tx_view bookkeeping.
    breaks: the diagnostic summary screen after REC; upload progress and result screens stay."""
    main = wifi(root) / "main.rs"
    edit(main, "        let line=summary.log_line();\n        log!(core::str::from_utf8(line.text()).unwrap_or(\"?\"));\n", "")
    edit(main, "        screens::summary(self.canvas,&summary);\n", "")


@variant
def no_typing(root, write):
    """No on-screen typing of SSID and password: needs a config record or launch.py values.
    breaks: first-run typing of the Wi-Fi name and password on the device."""
    edit(wifi(root) / "main.rs", "        if name[0]==0 {\n            self.s.typed.fill(0);\n            if !self.type_text(b\"SSID\",b\"\",b\"Network name\",SSID_MOST,name_ok){return}\n            name=name_copy(until_zero(&self.s.typed));\n            self.s.typed.fill(0);\n            if !self.type_text(b\"Password\",until_zero(&name),b\"Empty for open\",PASS_MOST,pass_ok){\n                self.s.typed.fill(0);\n                return\n            }\n        }",
         "        if name[0]==0 { return }")


# ---- RAM only ----

@variant
def tcp_rxb_4k(root, write):
    """TCP receive buffer 4096 per connection (default 8192). RAM only. Risk: upload throughput."""
    edit(wifi(root) / "tcp.rs", "pub const RXB: usize = 8192;", "pub const RXB: usize = 4096;")


@variant
def one_font(root, write):
    """Face::Big draws with the small font; FONT_B (about 4 KiB of tables) drops out.
    breaks: the look of titles and messages (smaller text); layout code uses the same metrics API."""
    edit(root / "kit/canvas.rs", "if f == Face::Big { &FONT_B } else { &FONT_XS }", "{ let _ = f; &FONT_XS }")
    edit(root / "kit/canvas.rs", "use crate::font::{FONT_B, FONT_XS, Font};", "use crate::font::{FONT_XS, Font};")


@variant
def state_trim(root, write):
    """Remove the Wi-Fi list, heard-AP table and the two 4 KiB file buffers from STATE (unused by the flasher).
    RAM only (about 8 KiB .bss), no behaviour change."""
    main = wifi(root) / "main.rs"
    for old in ["    list: List,\n", "    heard: [Ap; MOST_HEARD],\n    heard_count: usize,\n",
                "    text: [u8; TEXT_MOST],\n    out: [u8; TEXT_MOST],\n    text_n: usize,\n",
                "    locked: Note,\n",
                "    list: List::new(),\n", "    heard: [Ap::new(); MOST_HEARD],\n    heard_count: 0,\n",
                "    text: [0; TEXT_MOST],\n    out: [0; TEXT_MOST],\n    text_n: 0,\n", "    locked: None,\n"]:
        edit(main, old, "")


@variant
def conns_1(root, write):
    """One TCP connection instead of two (TCP and the receiver's slots shrink). RAM only.
    breaks: a browser's second parallel connection (preconnect, favicon) is refused or evicted;
    risk of a stalled upload. Device test needed."""
    edit(wifi(root) / "tcp.rs", "pub const CONNS: usize = 2;", "pub const CONNS: usize = 1;")
