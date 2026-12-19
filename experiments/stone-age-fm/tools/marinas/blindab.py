"""Blind, equal-loudness A/B(/C...) listening sets.

`build_set(out_dir, trials, sr, seed, ...)` writes neutral-named wav files and a page (index.html and
index.md) that reveal nothing about which candidate is which. The labels live only in a separate key
file (`key.json`, written outside the page's directory by default), so a listener never sees it.

trials: list of dicts `{"name": str, "candidates": {candidate_id: np.ndarray | path-to-wav}, "reference": optional}`.
A `reference` (e.g. the original) is shown first, labelled "Reference", and is not shuffled.
No audio is stored in git: point `out_dir` under scratch/.
"""
from __future__ import annotations

import html
import json
import random
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from .score import match_loudness

LABELS = "ABCDEFGHIJKLMNOP"


def _load(x, sr):
    if isinstance(x, (str, Path)):
        rate, data = wavfile.read(str(x))
        if data.dtype.kind in "iu":
            data = data.astype(np.float64) / np.iinfo(data.dtype).max
        data = data.astype(np.float64)
        if data.ndim > 1:
            data = data.mean(axis=1)
        if rate != sr:
            from scipy.signal import resample_poly
            from math import gcd
            g = gcd(int(rate), int(sr))
            data = resample_poly(data, sr // g, rate // g)
        return data
    return np.asarray(x, dtype=np.float64)


def _write(path: Path, x, sr):
    wavfile.write(str(path), sr, (np.clip(x, -1, 1) * 32767).astype(np.int16))


def build_set(out_dir, trials, sr=44100, seed=0, title="Blind listening set", key_path=None):
    """Write the page and the key. Returns the key dict (also saved to key_path)."""
    out = Path(out_dir)
    (out / "audio").mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    key = {"seed": seed, "sr": sr, "title": title, "trials": []}
    sections_html, sections_md = [], []
    for ti, trial in enumerate(trials, 1):
        ids = list(trial["candidates"])
        order = ids[:]
        rng.shuffle(order)
        sigs = [_load(trial["candidates"][c], sr) for c in order]
        ref = _load(trial["reference"], sr) if trial.get("reference") is not None else None
        levelled = match_loudness(sigs + ([ref] if ref is not None else []), sr)
        cand_rows, ref_name = [], None
        if ref is not None:
            ref_name = f"audio/t{ti:02d}_ref.wav"
            _write(out / ref_name, levelled[-1], sr)
        mapping = {}
        for li, (cid, sig) in enumerate(zip(order, levelled[:len(order)])):
            label = LABELS[li]
            fname = f"audio/t{ti:02d}_{label.lower()}.wav"
            _write(out / fname, sig, sr)
            cand_rows.append((label, fname))
            mapping[label] = cid
        key["trials"].append({"trial": ti, "name": trial["name"], "labels": mapping,
                              "reference": ref_name is not None, "equal_loudness": "A-weighted gated RMS"})
        h = [f"<section><h2>Trial {ti}</h2>"]
        m = [f"## Trial {ti}", ""]
        if ref_name:
            h.append(f'<p>Reference <audio controls preload="none" src="{ref_name}"></audio></p>')
            m.append(f"- Reference: [{ref_name}]({ref_name})")
        for label, fname in cand_rows:
            h.append(f'<p><b>{label}</b> <audio controls preload="none" src="{fname}"></audio></p>')
            m.append(f"- {label}: [{fname}]({fname})")
        opts = "".join(f'<label><input type="radio" name="t{ti}" value="{l}"> {l}</label> ' for l, _ in cand_rows)
        h.append(f'<p>Prefer: {opts}<label><input type="radio" name="t{ti}" value="tie"> no difference</label></p></section>')
        m += ["", "Preferred: ____", ""]
        sections_html.append("\n".join(h))
        sections_md.append("\n".join(m))
    page = f"""<!doctype html><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>body{{font:16px system-ui;max-width:42rem;margin:2rem auto;padding:0 1rem}}section{{border-top:1px solid #ccc;padding:.5rem 0}}audio{{vertical-align:middle;width:18rem}}</style>
<h1>{html.escape(title)}</h1><p>Levels are matched. Pick your preference per trial, then copy the answers.</p>
{chr(10).join(sections_html)}
<button onclick="var r={{}};document.querySelectorAll('input:checked').forEach(function(i){{r[i.name]=i.value}});document.getElementById('o').value=JSON.stringify(r)">Copy answers</button>
<textarea id="o" rows="3" style="width:100%"></textarea>
"""
    (out / "index.html").write_text(page)
    (out / "index.md").write_text(f"# {title}\n\nLevels are matched. Write your preference per trial.\n\n" + "\n".join(sections_md))
    kp = Path(key_path) if key_path else out.parent / (out.name + "-key.json")
    kp.write_text(json.dumps(key, indent=2))
    return key


def unblind(key, answers):
    """Map listener answers {'t1': 'A', ...} to candidate ids using the key. 'tie' is kept."""
    res = {}
    for t in key["trials"]:
        a = answers.get(f"t{t['trial']}")
        if a is not None:
            res[t["name"]] = a if a == "tie" else t["labels"][a]
    return res
