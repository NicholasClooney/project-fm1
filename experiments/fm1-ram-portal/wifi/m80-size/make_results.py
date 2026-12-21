"""Write wifi/m80-size/results.md from scratch/m80/summary.json (made by measure_all.py).
    python3 -B wifi/m80-size/make_results.py"""
import json
from pathlib import Path

S = json.loads(Path("scratch/m80/summary.json").read_text())
BASE = {"write": S["default-write"], "dry": S["default-dry"]}

# name: (what it is, risk, effort, what it breaks, safe for v1)
META = {
    "server-bss": ("SERVER (receiver, session, dry shadow) moved from .data to .bss, built in place at start and after each session", "low", "S", "nothing; +5.7 KiB (write) / +9.8 KiB (dry) .bss, stack frame unchanged (run 7,924 B vs 7,968 B)", "yes"),
    "link-o2": ("LTO codegen `--plugin-opt=O2` instead of O3", "low-med (different code, same source; device test)", "XS", "nothing by design; codegen change, retest radio join and an upload", "yes, after one device pass"),
    "outliner": ("`-mllvm -enable-machine-outliner=always` at link", "low-med (call overhead, new code shapes)", "XS", "nothing by design; slightly slower", "yes, after one device pass"),
    "inline-0": ("`-inline-minsize-hint-threshold=0 -inline-threshold=0` at link (default 50)", "low-med", "XS", "nothing by design; slower", "yes, after one device pass"),
    "page-gz": ("page stored gzip (level 9, mtime 0), served with `Content-Encoding: gzip`", "low", "S", "clients without gzip (curl without `--compressed`); every browser inflates it", "yes"),
    "page-min": ("page: strip indentation and blank lines", "low", "XS", "nothing", "yes (tiny gain)"),
    "no-log": ("`log!` compiled out", "low", "XS", "post-run log (`tools/applog.py`) and its texts; crash handler text stays", "v1 maybe: loses the main debug channel"),
    "no-diag": ("drop the end-of-session summary: log line and `screens::summary`", "low", "XS", "the diagnostic summary screen after REC", "yes"),
    "no-qr": ("portal shows `http://IP/#KEY` as text instead of a QR", "low", "S", "scan-to-open; the user types the URL and key", "no (QR is the intended UX)"),
    "no-typing": ("no on-screen SSID and password typing", "low", "XS", "first-run typing; needs the config record or `launch.py` values", "no, unless the config sector is the only path"),
    "one-font": ("`Face::Big` draws with the small font; FONT_B tables drop", "low", "XS", "text looks smaller; layout metrics reused, needs a visual check", "maybe"),
    "size-attrs": ("every `optimize(speed)` becomes `optimize(size)` (crypto, TCP, radio, canvas)", "high (RF register timing, PBKDF2 time)", "XS", "possible radio calibration or join failure; slower key derivation and TCP", "no, until a device run proves the radio"),
    "size-attrs-crypto": ("`optimize(speed)` to size in `sha1hw.rs` and `wifi_crypto.rs`", "med (join slower; PBKDF2 4096 rounds)", "XS", "slower join", "device test"),
    "size-attrs-tcp": ("`optimize(speed)` to size in `tcp.rs`", "med (upload throughput)", "XS", "slower TCP", "device test"),
    "size-attrs-rf": ("`optimize(speed)` to size in `fm1_ble_rf.rs` (radio program executor)", "high (RF timing)", "XS", "possible radio failure", "no"),
    "size-attrs-rfcal": ("`optimize(speed)` to size in `fm1_rf_cal.rs`", "high; also gets bigger (+2.8 KiB)", "XS", "worse", "no"),
    "size-attrs-net": ("`optimize(speed)` to size in `net.rs`", "med", "XS", "slower frame path", "device test"),
    "size-attrs-canvas": ("`optimize(speed)` to size in `kit/canvas.rs`", "low", "XS", "slower screen refresh", "yes"),
    "size-attrs-sha1hw": ("`optimize(speed)` to size in `sha1hw.rs`", "med", "XS", "slower SHA-1", "device test"),
    "size-attrs-wcrypto": ("`optimize(speed)` to size in `wifi_crypto.rs`", "med", "XS", "slower join", "device test"),
    "size-attrs-ble": ("`optimize(speed)` to size in `fm1_ble.rs`", "low", "XS", "none measurable", "yes (no gain)"),
    "size-attrs-wifi": ("`optimize(speed)` to size in `fm1_wifi.rs`", "low", "XS", "bigger", "no"),
    "size-attrs-mem": ("`optimize(speed)` to size in `kit/mem.rs`", "low", "XS", "no change", "no gain"),
    "size-attrs-pixel": ("`optimize(speed)` to size in `kit/pixel.rs`", "low", "XS", "no change", "no gain"),
    "opt-s": ("RUST_OPT=s instead of z", "low", "XS", "bigger than z", "no"),
    "link-o1": ("LTO codegen `--plugin-opt=O1`", "low", "XS", "bigger than O3", "no"),
    "inline-150": ("inline minsize hint 150", "low", "XS", "bigger", "no"),
    "icf": ("`--icf=all`", "low", "XS", "no effect", "no gain"),
    "mergefunc": ("`-enable-merge-functions`", "low", "XS", "60 B", "no gain"),
    "state-trim": ("remove the Wi-Fi list, heard-AP table and two 4 KiB file buffers from `STATE` (unused here)", "low", "S", "nothing; RAM only", "yes"),
    "conns-1": ("one TCP connection instead of two", "med-high (a browser's second connection is refused or evicts)", "S", "stalled upload risk", "device test, RAM only"),
    "tcp-rxb-4k": ("TCP receive buffer 4096 per connection (8192)", "med (throughput)", "XS", "slower upload", "device test, RAM only"),
    "opt-2": ("RUST_OPT=2", "-", "XS", "does not fit the slot: .bss and .stacks overflow", "no"),
    "link-oz": ("`--plugin-opt=Oz`", "-", "XS", "lld accepts only a number (O0 to O3): not linkable", "no"),
}

T1 = "server-bss+page-gz+link-o2+outliner+inline-0+state-trim"
TIERS = [
    ("T0 server-bss+page-gz+link-o2+outliner+inline-0 (no RAM trim)", "server-bss+page-gz+link-o2+outliner+inline-0"),
    ("T1 = T0 + state-trim (no feature lost)", T1),
    ("T2 = T1 + no-log + no-diag", T1 + "+no-log+no-diag"),
    ("T3 = T2 + no-qr + no-typing + one-font", T1 + "+no-log+no-diag+no-qr+no-typing+one-font"),
    ("T4 = T3 + size-attrs-crypto + size-attrs-tcp", T1 + "+no-log+no-diag+no-qr+no-typing+one-font+size-attrs-crypto+size-attrs-tcp"),
    ("T5 = T3 + size-attrs (all speed attributes)", T1 + "+no-log+no-diag+no-qr+no-typing+one-font+size-attrs"),
]


def d(name, mode, key):
    v = S.get(f"{name}-{mode}")
    if not v or "app" not in v:
        return None
    return v[key] - BASE[mode][key]


def fmt(x):
    return "n/a" if x is None else f"{x:+,}"


def main():
    b, y = BASE["write"], BASE["dry"]
    out = ["# M80 size variants (worker A): measured data", "",
           "Every number is a real link on PI32v2 LLVM 23.1.8-1 / Rust 1.100.1-1 (fat LTO, `-Oz`-class, `panic=immediate-abort`, "
           "no `fmt`: the default build already has those). Sizes are the APP1 file in bytes; the change is against the default "
           f"build of the same mode. Default: write **{b['app']:,}** B, dry **{y['app']:,}** B; `.bss` {b['bss']:,} B; slot limit 126,976 B "
           f"(0x1F000). Hashes of both defaults match M79 (`183eb92c...` dry, `008b5c4b...` write). Nothing ran on a device: every "
           "behaviour column is a prediction from the source.", "",
           "Reproduce: `python3 -B wifi/m80-size/build_variant.py --opt NAME[,NAME] [--write]` (outputs in `scratch/m80/`), "
           "`python3 -B wifi/m80-size/measure_all.py --only a,b` or `--combo a,b+c`, `python3 -B wifi/m80-size/sizemap.py ELF`, "
           "`python3 -B wifi/m80-size/check.py`. Effort: XS under 10 lines of patch, S a small patch.", "",
           "## Single options", "",
           "| Option | What | APP1 write | APP1 dry | .bss (write) | Risk | Effort | Breaks | Safe for v1 |", "|---|---|---:|---:|---:|---|---|---|---|"]
    order = sorted(META, key=lambda n: (d(n, "write", "app") if d(n, "write", "app") is not None else 10**9))
    for n in order:
        what, risk, eff, breaks, safe = META[n]
        out.append(f"| `{n}` | {what} | {fmt(d(n, 'write', 'app'))} | {fmt(d(n, 'dry', 'app'))} | {fmt(d(n, 'write', 'bss'))} | {risk} | {eff} | {breaks} | {safe} |")
    out += ["", "Notes: `.bss` jumps of 4 B are link alignment. A single option's saving is not additive with the others: "
            "LTO inlining changes (the speed attributes alone sum to about -9 KiB, together -14.7 KiB).", "",
            "## Combinations", "",
            "| Combo | APP1 write | vs default | APP1 dry | vs default | .bss write | slot free write |", "|---|---:|---:|---:|---:|---:|---:|"]
    for title, key in TIERS:
        w, dr = S.get(f"{key}-write"), S.get(f"{key}-dry")
        if not w or "app" not in w:
            continue
        out.append(f"| {title} | {w['app']:,} | {w['app'] - b['app']:+,} | {dr['app']:,} | {dr['app'] - y['app']:+,} | {w['bss']:,} | {w['slot_free']:,} |")
    out += ["", "## Where the bytes are (default write build)", "",
            "Fat LTO inlines most small functions into `App::run` (17 KiB), so a symbol table is coarse; the marginal numbers above are the "
            "reliable per-feature cost. `sizemap.py` prints groups and top symbols. Default write build, `.text` 94,304 B including "
            "rodata and `.data`:", "",
            "| Piece | Bytes (approx) | Source |", "|---|---:|---|",
            "| `App::run` (join, serve loop, screens, inlined helpers) | 16,800 | symbol |",
            "| radio program executor `Rf::exec` + `before_187` + `PROG` table | 8,400 + 5,400 + 5,800 | symbol |",
            "| `SERVER` (.data with zeros) | 5,672 | symbol; moved by `server-bss` |",
            "| fonts (`FONT_B` 3,747 + `FONT_XS` 2,554 + tables) | ~7,300 | symbol; `one-font` -4,320 |",
            "| QR encoder | ~700 | `no-qr` -644 |",
            "| log texts and TCP/receiver diagnostics (strings ~10.7 KiB in total) | | `no-log` -2,212, `no-diag` -4,200 |",
            "| typing screens and `textentry` | | `no-typing` -2,548 |",
            "| page HTML/JS | 3,330 | `page-gz` -1,680 |",
            "| wifi stack (`wifi_sta`, `wifi_ip`, crypto, sha1hw, frames, net) | ~11,500 | symbol group |",
            "| flasher (receiver, engine, guard, config) | ~3,000 | symbol group |", "",
            "RAM (`.bss` 164,784 B): `CANVAS` 115,368 B (240x240 RGB565 frame buffer, the biggest single item), `TCP` 24,832, `STATE` 11,060 "
            "(8.2 KiB unused file buffers: `state-trim` takes them), `OUT_BYTES` 7,680, `DMA` 3,236, `BUF` 3,072. Shrinking `CANVAS` means "
            "banded drawing; not attempted.", "",
            "## Not done and why", "",
            "- The radio tables and executor (`PROG`, `Rf::exec`, `before_187`, `AGC`, `ble_rf_tables`, `fm1_rf_cal`, about 25 KiB) are "
            "the Wi-Fi radio bring-up. Cutting any of it cannot be judged without a radio test: no variant was made.",
            "- `panic=abort` and no-`fmt` are already in the default build (no `core::fmt` symbol is linked).",
            "- Dropping dry code from the write build (and the reverse) is already so: the mode is compiled in, and the dry-only shadow "
            "is the 4 KiB `0xFF` part of `SERVER` (`server-bss` removes it from the dry image: 98,464 to 88,860).",
            "- Smaller QR encoder: the encoder is about 700 B, so replacing it gains less than that.",
            "- `Oz` at link: not accepted by this lld. `opt-level=2`: overflows the slot.", ""]
    Path("wifi/m80-size/results.md").write_text("\n".join(out))


if __name__ == "__main__":
    main()
