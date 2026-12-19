"""Cross-track excerpt selector: the cleanest isolated excerpts per instrument class.

Classes are Demucs stems (bass, drums, other, vocals) refined by a feature label
(see `feature_class`). A window is clean when its stem dominates the mix, is
active throughout, and its envelope does not follow the other stems (bleed).
Stems of synthetic game music leak, so isolation is a ranking hint, not truth.
"""
from __future__ import annotations
import json
from dataclasses import dataclass, asdict
from pathlib import Path
import numpy as np
from .audio_io import load_mono

STEMS = ("bass", "drums", "other", "vocals")
SR = 22050
FRAME = 1024
HOP = 512


@dataclass
class Excerpt:
    track: str
    stem: str
    cls: str
    t0: float
    dur: float
    isolation: float      # stem energy share of the four-stem mix, 0..1
    active: float         # fraction of frames above -40 dB of the stem peak
    bleed: float          # envelope correlation with the other stems, 0..1
    clean: float          # ranking score
    features: dict

    def to_dict(self):
        return asdict(self)


def _frames_energy(x: np.ndarray) -> np.ndarray:
    n = 1 + max(0, (len(x) - FRAME) // HOP)
    idx = np.arange(FRAME)[None, :] + HOP * np.arange(n)[:, None]
    return (x[idx] ** 2).mean(axis=1)


def _spec_features(x: np.ndarray) -> dict:
    """Centroid (Hz), flatness, onset rate (/s), register (Hz of strongest bin) over a window."""
    n = 1 + max(0, (len(x) - FRAME) // HOP)
    idx = np.arange(FRAME)[None, :] + HOP * np.arange(n)[:, None]
    mag = np.abs(np.fft.rfft(x[idx] * np.hanning(FRAME), axis=1)) + 1e-9
    freqs = np.fft.rfftfreq(FRAME, 1 / SR)
    mean = mag.mean(axis=0)
    cent = float((mean * freqs).sum() / mean.sum())
    flat = float(np.exp(np.log(mag).mean(axis=1)).mean() / mag.mean(axis=1).mean())
    flux = np.maximum(0, np.diff(np.log(mag), axis=0)).sum(axis=1)
    thr = flux.mean() + 1.5 * flux.std()
    peaks = (flux[1:-1] > thr) & (flux[1:-1] > flux[:-2]) & (flux[1:-1] >= flux[2:])
    dur = len(x) / SR
    low = freqs < 2000
    reg = float(freqs[low][np.argmax(mean[low])])
    return {"centroid_hz": cent, "flatness": flat, "onsets_per_s": float(peaks.sum() / dur), "peak_hz": reg}


def feature_class(stem: str, f: dict) -> str:
    """Refine a stem into an instrument class from window features."""
    if stem == "drums":
        return "drums-noisy" if f["flatness"] > 0.08 else "drums-tonal"
    if stem == "bass":
        return "bass-sub" if f["centroid_hz"] < 300 else "bass-synth"
    if stem == "vocals":
        return "lead-voice"
    # other: melodic/chordal content
    if f["onsets_per_s"] > 4:
        return "other-pluck"
    return "other-sustain"


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    if a.std() < 1e-12 or b.std() < 1e-12:
        return 0.0
    return float(max(0.0, np.corrcoef(a, b)[0, 1]))


def analyze_track(track_dir: Path, win_s: float = 4.0, hop_s: float = 2.0, min_active: float = 0.6) -> list[Excerpt]:
    stems = {}
    for s in STEMS:
        p = Path(track_dir) / f"{s}.wav"
        if p.exists():
            stems[s], _ = load_mono(p, SR)
    if len(stems) < 2:
        return []
    n = min(len(v) for v in stems.values())
    stems = {k: v[:n] for k, v in stems.items()}
    env = {k: _frames_energy(v) for k, v in stems.items()}
    total_env = sum(env.values()) + 1e-12
    out = []
    fpw = int(win_s * SR / HOP)
    fph = int(hop_s * SR / HOP)
    nfr = len(total_env)
    for s, e in env.items():
        peak = e.max() + 1e-12
        others = sum(v for k, v in env.items() if k != s)
        for a in range(0, max(1, nfr - fpw + 1), fph):
            b = a + fpw
            if b > nfr:
                break
            ew, tw = e[a:b], total_env[a:b]
            active = float((ew > peak * 1e-4).mean())
            if active < min_active:
                continue
            iso = float(ew.sum() / tw.sum())
            bleed = _corr(ew, others[a:b])
            level = float(min(1.0, ew.mean() / (peak * 0.05)))
            clean = iso * active * (1 - 0.5 * bleed) * level
            seg = stems[s][a * HOP : a * HOP + int(win_s * SR)]
            f = _spec_features(seg)
            out.append(Excerpt(Path(track_dir).name, s, feature_class(s, f), a * HOP / SR, win_s,
                               iso, active, bleed, float(clean), f))
    return out


def select(excerpts: list[Excerpt], per_class: int = 8, per_track: int = 2, min_gap_s: float = 4.0) -> dict[str, list[Excerpt]]:
    """Top excerpts per class by cleanliness; at most `per_track` per track, no overlaps."""
    by_cls: dict[str, list[Excerpt]] = {}
    for ex in sorted(excerpts, key=lambda e: -e.clean):
        picked = by_cls.setdefault(ex.cls, [])
        if len(picked) >= per_class:
            continue
        same = [p for p in picked if p.track == ex.track]
        if len(same) >= per_track:
            continue
        if any(abs(p.t0 - ex.t0) < min_gap_s for p in same):
            continue
        picked.append(ex)
    return by_cls


def build_catalog(stems_root: Path, out: Path, tracks: list[str] | None = None, **kw) -> dict:
    stems_root = Path(stems_root)
    names = tracks or sorted(p.name for p in stems_root.iterdir() if p.is_dir())
    allx: list[Excerpt] = []
    for t in names:
        allx += analyze_track(stems_root / t)
    sel = select(allx, **kw)
    cat = {"stems_root": str(stems_root), "n_windows": len(allx),
           "classes": {c: [e.to_dict() for e in v] for c, v in sorted(sel.items())}}
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(cat, indent=1, ensure_ascii=False))
    return cat


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stems", default="scratch/stems")
    ap.add_argument("--out", default="scratch/marinas-lab/excerpts.json")
    ap.add_argument("--tracks", nargs="*")
    ap.add_argument("--per-class", type=int, default=8)
    a = ap.parse_args()
    c = build_catalog(Path(a.stems), Path(a.out), a.tracks, per_class=a.per_class)
    for k, v in c["classes"].items():
        print(k, len(v), [f"{e['track']}@{e['t0']:.0f}s" for e in v[:4]])
