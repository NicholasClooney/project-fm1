"""Build a static page to judge t1's sample drum kit by ear, one row per sound.

    python -I tools/t1_sample_review.py <original.wav> <classes.json> <kit.json> <templates folder> <matches.json> <out folder>

Per sound: the original hit, our sample, the two as an A/B file, and up to
two other ranked candidates from <matches.json> (`match` output). Verdicts
and notes are kept in the browser and exported as plain text. The folder
holds game audio: keep it out of the repository. Serve it with

    python3 -I tools/t1_sample_review.py serve <out folder> <port>

which answers byte-range requests (phones need them to play audio) on all
network interfaces. The serve command needs only the standard library.
"""
import html
import http.server
import json
import re
import sys
from pathlib import Path

SR = 44100
ALTERNATIVES = 2
GAP = 0.35  # seconds of silence between the parts of an A/B file


def load():
    """The audio modules, loaded only to build (serving needs none of them)."""
    global np, sf, drums
    import numpy as np
    import soundfile as sf
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import t1_sample_drums as drums


def write(folder, name, x):
    x = np.asarray(x, float)
    wav = folder / (name + ".wav")
    sf.write(wav, x, SR, subtype="PCM_16")
    drums.to_m4a(wav, keep_wav=False)
    return name + ".m4a"


def cuts(kit, orig, name, cls):
    """(original hit, our note at the same loudness inside the sound's band), faded at the ends."""
    h = cls["hits"][0]
    o, ours, pre = drums.hit_pair(kit, orig, name, cls, h)
    o[:pre // 2] *= np.linspace(0, 1, pre // 2)
    o[-441:] *= np.linspace(1, 0, 441)
    ours[-441:] *= np.linspace(1, 0, 441)
    n = int(h["len"] * SR) + pre
    ours = ours * drums.band_rms(o, cls["lo"], cls["hi"], n) / (drums.band_rms(ours, cls["lo"], cls["hi"], n) + 1e-12)
    return o, ours


def describe(v):
    parts = ["%+.1f st" % v["shift_st"]]
    if v.get("decay"):
        parts.append("decay %d ms" % round(v["decay"] * 1000))
    if v.get("lowpass"):
        parts.append("low-pass %d Hz" % v["lowpass"])
    if v.get("glide"):
        parts.append("bends %+.1f st" % v["glide"][1])
    if v.get("delay"):
        parts.append("%d ms late" % round(v["delay"] * 1000))
    return ", ".join(parts)


def alternatives(kit, name, rows):
    """The best ranked candidates that are not the chosen sample: (row, voice settings)."""
    v = kit.voices[name]
    out = []
    for r in rows:
        if (r["bank"], r["sample"]) == (v["bank"], v["sample"]) or r.get("distance_db") is None:
            continue
        alt = {k: v[k] for k in ("name", "pan", "choke", "gain_db") if k in v}
        alt.update(bank=r["bank"], sample=r["sample"], shift_st=r["shift_st"], offset_ms=r.get("lag_ms", 0.0))
        if r.get("decay"):
            alt["decay"] = r["decay"]
        out.append((r, alt))
        if len(out) == ALTERNATIVES:
            break
    return out


def build(original, classes_path, kit_path, templates_dir, matches_path, out):
    load()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    kit = drums.Kit(kit_path)
    orig, sr = sf.read(original)
    assert sr == SR, "original must be 44.1 kHz"
    classes = drums.load_classes(classes_path)
    templates = np.load(Path(templates_dir) / "templates.npz")
    meta = json.loads((Path(templates_dir) / "templates.json").read_text())
    matches = json.loads(Path(matches_path).read_text()) if matches_path else {}
    gap = np.zeros(int(GAP * SR))
    rows = []
    for number, name in enumerate(kit.voices, 1):
        cls, v = classes.get(name), kit.voices[name]
        if cls is None:
            continue
        o, ours = cuts(kit, orig, name, cls)
        peak = max(np.abs(o).max(), np.abs(ours).max(), 1e-9)
        scale = 0.7 / peak
        stem = "%02d_%s" % (number, name)
        row = dict(name=name, label=cls.get("label", ""), sample=v["sample"], bank=v["bank"], settings=describe(v),
                   distance=None, alts=[],
                   original=write(out, stem + "_original", o * scale),
                   ours=write(out, stem + "_ours", ours * scale),
                   ab=write(out, stem + "_ab", np.concatenate([o, gap, ours, gap, gap, o, gap, ours]) * scale))
        if name in meta:
            row["distance"] = round(drums.voice_distance(kit, name, templates[name], meta[name]["lo"], meta[name]["hi"]), 1)
        keep = dict(v)
        for k, (r, alt) in enumerate(alternatives(kit, name, matches.get(name, [])), 1):
            v.clear()
            v.update(alt)
            kit._notes.clear()
            _, theirs = cuts(kit, orig, name, cls)
            theirs = theirs * min(scale, 0.9 / max(np.abs(theirs).max(), 1e-9))
            row["alts"].append(dict(sample=r["sample"], bank=r["bank"], settings=describe(v), distance=r["distance_db"],
                                    file=write(out, "%s_alt%d" % (stem, k), theirs)))
        v.clear()
        v.update(keep)
        kit._notes.clear()
        rows.append(row)
        print(stem, row["sample"], row["distance"], [a["sample"] for a in row["alts"]], flush=True)
    (out / "index.html").write_text(page(rows))
    return rows


def player(title, file):
    return '<div class="p"><span>%s</span><audio controls preload="none" src="%s"></audio></div>' % (html.escape(title), html.escape(file))


def page(rows):
    cards = []
    for r in rows:
        dist = "template distance %.1f dB" % r["distance"] if r["distance"] is not None else "no template"
        choice = ['<label><input type="radio" name="pick-%s" value="" checked> keep %s</label>' % (r["name"], html.escape(r["sample"]))]
        alts = []
        for a in r["alts"]:
            title = "%s (%s, %s, %.1f dB)" % (a["sample"], a["bank"], a["settings"], a["distance"])
            alts.append(player("Other: " + title, a["file"]))
            choice.append('<label><input type="radio" name="pick-%s" value="%s"> use %s</label>' % (
                r["name"], html.escape(a["sample"] + " / " + a["bank"], quote=True), html.escape(a["sample"])))
        cards.append('''<section data-sound="%s">
<h2>%s <small>%s</small></h2>
<p class="m">%s, %s, %s. %s.</p>
%s%s%s%s
<div class="v">%s</div>
%s
<textarea placeholder="note" rows="2"></textarea>
</section>''' % (
            r["name"], r["name"], html.escape(r["label"]), html.escape(r["sample"]), html.escape(r["bank"]),
            html.escape(r["settings"]), dist,
            player("Original", r["original"]), player("Ours", r["ours"]), player("Original, ours, twice", r["ab"]), "".join(alts),
            "".join('<label><input type="radio" name="verdict-%s" value="%s"> %s</label>' % (r["name"], w, w)
                    for w in ("good", "close", "wrong")),
            '<div class="v">%s</div>' % "".join(choice) if r["alts"] else ""))
    return PAGE.replace("@CARDS@", "\n".join(cards))


PAGE = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>t1 sample drums: review by ear</title>
<style>
body{font:16px/1.4 -apple-system,system-ui,sans-serif;margin:0 auto;max-width:720px;padding:12px 12px 90px;background:#161616;color:#e8e8e8}
h1{font-size:20px} h2{font-size:18px;margin:0 0 2px} small{font-weight:normal;color:#aaa}
section{background:#222;border-radius:10px;padding:12px;margin:12px 0;border-left:6px solid #444}
section.good{border-color:#3a9a4a} section.close{border-color:#c9a227} section.wrong{border-color:#c0443c}
.m{margin:0 0 8px;color:#bbb;font-size:14px} .p{margin:6px 0} .p span{display:block;font-size:13px;color:#ccc}
audio{width:100%;height:36px} .v{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
.v label{background:#333;border-radius:8px;padding:8px 12px} textarea{width:100%;box-sizing:border-box;background:#111;color:#eee;border:1px solid #444;border-radius:8px;padding:8px;font:inherit}
#bar{position:fixed;left:0;right:0;bottom:0;background:#000;padding:10px;display:flex;gap:10px;justify-content:center;align-items:center}
button{font:inherit;padding:10px 16px;border-radius:8px;border:0;background:#2f6fde;color:#fff} #clear{background:#555}
#out{width:100%;box-sizing:border-box;display:none;margin-top:10px} #count{color:#aaa;font-size:14px}
</style></head><body>
<h1>t1 sample drums: review by ear</h1>
<p class="m">Each row: one hit of the original, then our sample at the same loudness. Mark it, add a note, pick another sample if one is closer, then press "Copy all" and paste the text back.</p>
@CARDS@
<textarea id="out" rows="10" readonly></textarea>
<div id="bar"><span id="count"></span><button id="copy">Copy all</button><button id="clear">Clear</button></div>
<script>
var KEY = "t1-sample-drums-review-v1";
var state = {};
try { state = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) {}
var sections = Array.prototype.slice.call(document.querySelectorAll("section"));
function save() { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) {} show(); }
function show() {
  var done = 0;
  sections.forEach(function (s) {
    var d = state[s.dataset.sound] || {};
    s.className = d.verdict || "";
    if (d.verdict) done++;
  });
  document.getElementById("count").textContent = done + " of " + sections.length + " judged";
}
function text() {
  return "t1 sample drums review\\n" + sections.map(function (s) {
    var d = state[s.dataset.sound] || {};
    return s.dataset.sound + ": " + (d.verdict || "not judged") + (d.pick ? " | use instead: " + d.pick : "") + (d.note ? " | " + d.note.replace(/\\s+/g, " ") : "");
  }).join("\\n");
}
sections.forEach(function (s) {
  var name = s.dataset.sound, d = state[name] || {};
  s.querySelectorAll("input[type=radio]").forEach(function (r) {
    var field = r.name.indexOf("verdict-") === 0 ? "verdict" : "pick";
    if ((d[field] || "") === r.value && (field === "pick" || d.verdict)) r.checked = true;
    r.addEventListener("change", function () { (state[name] = state[name] || {})[field] = r.value; save(); });
  });
  var note = s.querySelector("textarea");
  note.value = d.note || "";
  note.addEventListener("input", function () { (state[name] = state[name] || {}).note = note.value; save(); });
});
document.addEventListener("play", function (e) {
  document.querySelectorAll("audio").forEach(function (a) { if (a !== e.target) a.pause(); });
}, true);
document.getElementById("copy").addEventListener("click", function () {
  var out = document.getElementById("out"), button = this;
  out.style.display = "block"; out.value = text(); out.focus(); out.select();
  var ok = false;
  try { ok = document.execCommand("copy"); } catch (e) {}
  if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(out.value);
  button.textContent = ok ? "Copied" : "Select and copy the text above";
  setTimeout(function () { button.textContent = "Copy all"; }, 2500);
});
document.getElementById("clear").addEventListener("click", function () {
  if (!window.confirmClear) { window.confirmClear = true; this.textContent = "Press again to clear"; return; }
  state = {}; save(); location.reload();
});
show();
</script></body></html>
'''


def byte_range(header, size):
    """(first, last) byte of a Range header for a file of `size` bytes, or None when there is no usable range."""
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", (header or "").strip())
    if not m or not (m.group(1) or m.group(2)) or size == 0:
        return None
    if m.group(1) == "":
        first, last = max(0, size - int(m.group(2))), size - 1
    else:
        first, last = int(m.group(1)), min(int(m.group(2)) if m.group(2) else size - 1, size - 1)
    return (first, last) if first <= last else None


class Handler(http.server.SimpleHTTPRequestHandler):
    """Static files with byte ranges and the audio type phones expect."""
    extensions_map = dict(http.server.SimpleHTTPRequestHandler.extensions_map, **{".m4a": "audio/mp4"})

    def send_head(self):
        path = Path(self.translate_path(self.path))
        span = byte_range(self.headers.get("Range"), path.stat().st_size) if path.is_file() else None
        if span is None:
            return super().send_head()
        f = open(path, "rb")
        f.seek(span[0])
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(path)))
        self.send_header("Content-Range", "bytes %d-%d/%d" % (span[0], span[1], path.stat().st_size))
        self.send_header("Content-Length", str(span[1] - span[0] + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        self.remaining = span[1] - span[0] + 1
        return f

    def copyfile(self, source, outputfile):
        left = getattr(self, "remaining", None)
        if left is None:
            return super().copyfile(source, outputfile)
        self.remaining = None
        while left > 0:
            block = source.read(min(65536, left))
            if not block:
                break
            outputfile.write(block)
            left -= len(block)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def serve(folder, port):
    handler = lambda *a, **k: Handler(*a, directory=str(folder), **k)
    with http.server.ThreadingHTTPServer(("0.0.0.0", int(port)), handler) as server:
        print("serving %s on port %s" % (folder, port), flush=True)
        server.serve_forever()


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "serve":
        serve(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 7:
        build(*sys.argv[1:])
    else:
        sys.exit(__doc__)
