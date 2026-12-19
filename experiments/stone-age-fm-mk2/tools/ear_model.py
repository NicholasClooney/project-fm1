"""Small ridge "ear model": predict the user's blind rating of a candidate from audio features
measured against the original. Only for ranking and pruning search output, never a quality claim.

    uv run python tools/ear_model.py fit --round RESULTS.json:AUDIO_DIR [--round ...]   # LOO report + save model
    uv run python tools/ear_model.py rank CANDIDATE_DIR --original ORIGINAL.wav          # rank a directory

Library: score(candidate_wav, original_wav) -> float (predicted rating, about 1 to 5).
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile
from scipy.stats import spearmanr

SR = 22050
FEATURES = ["mrstft_sc", "mrstft_logmag", "high_band_ratio", "centroid_ratio", "attack_ratio", "tail_ratio", "note_match"]
SCRATCH = Path("scratch/ear")
MODEL_PATH = SCRATCH / "model.json"
CACHE_PATH = SCRATCH / "features.json"
CACHE_VERSION = 1


def load_mono(path, sr=SR):
    rate, x = wavfile.read(str(path))
    if x.dtype.kind in "iu":
        x = x.astype(np.float64) / np.iinfo(x.dtype).max if x.dtype.kind == "i" else (x.astype(np.float64) - 128) / 128
    else:
        x = x.astype(np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if rate != sr:
        g = np.gcd(int(rate), sr)
        x = signal.resample_poly(x, sr // g, int(rate) // g)
    return x


def stft_mag(x, n):
    _, _, z = signal.stft(x, nperseg=n, noverlap=n * 3 // 4, boundary=None, padded=False)
    return np.abs(z)


def chroma(mag, n):
    freqs = np.fft.rfftfreq(n, 1 / SR)
    ok = (freqs >= 55) & (freqs <= 2000)
    pc = np.round(12 * np.log2(freqs[ok] / 440.0)).astype(int) % 12
    out = np.zeros((12, mag.shape[1]))
    for k in range(12):
        out[k] = (mag[ok][pc == k] ** 2).sum(axis=0)
    return out


def features(cand, orig):
    """Feature dict of cand (mono array) against orig (same rate), trimmed to the shorter."""
    n = min(len(cand), len(orig))
    c, o = cand[:n], orig[:n]
    eps = 1e-9
    f = {}
    sc, lm = [], []
    for nfft in (512, 1024, 2048):
        a, b = stft_mag(c, nfft), stft_mag(o, nfft)
        sc.append(np.linalg.norm(a - b) / (np.linalg.norm(b) + eps))
        lm.append(np.mean(np.abs(np.log(a + 1e-5) - np.log(b + 1e-5))))
    f["mrstft_sc"], f["mrstft_logmag"] = float(np.mean(sc)), float(np.mean(lm))
    a, b = stft_mag(c, 1024), stft_mag(o, 1024)
    freqs = np.fft.rfftfreq(1024, 1 / SR)
    hi = freqs > 1000
    f["high_band_ratio"] = float(np.log(((a[hi] ** 2).sum() + eps) / ((a ** 2).sum() + eps)) - np.log(((b[hi] ** 2).sum() + eps) / ((b ** 2).sum() + eps)))
    cen = lambda m: (freqs[:, None] * m).sum() / (m.sum() + eps)
    f["centroid_ratio"] = float(np.log((cen(a) + eps) / (cen(b) + eps)))
    flux = lambda m: np.maximum(np.diff(np.log(m + 1e-5), axis=1), 0).sum(axis=0).mean()
    f["attack_ratio"] = float(np.log((flux(a) + eps) / (flux(b) + eps)))
    rms = lambda m: np.sqrt((m ** 2).sum(axis=0))
    tail = lambda m: (np.percentile(rms(m), 10) + eps) / (np.median(rms(m)) + eps)  # how deep the gaps between notes are
    f["tail_ratio"] = float(np.log(tail(a) / tail(b)))
    ca, cb = chroma(a, 1024), chroma(b, 1024)
    num = (ca * cb).sum(axis=0)
    den = np.linalg.norm(ca, axis=0) * np.linalg.norm(cb, axis=0)
    w = np.sqrt((cb ** 2).sum(axis=0))  # weight frames by how much original there is
    f["note_match"] = float((num / (den + eps) * w).sum() / (w.sum() + eps))
    return f


def _key(path, orig):
    h = hashlib.sha1()
    for p in (Path(path), Path(orig)):
        s = p.stat()
        h.update(f"{p.resolve()}|{s.st_size}|{s.st_mtime_ns}".encode())
    return h.hexdigest()


def cached_features(cand_wav, orig_wav, cache):
    k = _key(cand_wav, orig_wav)
    if k not in cache:
        cache[k] = features(load_mono(cand_wav), load_mono(orig_wav))
    return cache[k]


def load_cache(path=CACHE_PATH):
    try:
        d = json.loads(Path(path).read_text())
        return d["data"] if d.get("version") == CACHE_VERSION else {}
    except (OSError, ValueError, KeyError):
        return {}


def save_cache(cache, path=CACHE_PATH):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps({"version": CACHE_VERSION, "data": cache}))


def vec(f):
    return np.array([f[k] for k in FEATURES])


def ridge(X, y, alpha):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    ym = y.mean()
    w = np.linalg.solve(Z.T @ Z + alpha * np.eye(Z.shape[1]), Z.T @ (y - ym))
    return {"mu": mu.tolist(), "sd": sd.tolist(), "w": w.tolist(), "bias": float(ym)}


def predict(model, X):
    Z = (np.asarray(X) - model["mu"]) / model["sd"]
    return Z @ np.array(model["w"]) + model["bias"]


def loo(X, y, alpha):
    pred = np.array([predict(ridge(np.delete(X, i, 0), np.delete(y, i), alpha), X[i:i + 1])[0] for i in range(len(y))])
    rho = spearmanr(pred, y)[0]
    return pred, float(rho)


def collect(rounds, cache):
    """rounds: list of 'RESULTS.json:AUDIO_DIR'. Returns names, X, y. Audio is AUDIO_DIR/<id>.wav, original AUDIO_DIR/original.wav."""
    names, rows, ys = [], [], []
    for spec in rounds:
        res, audio = spec.rsplit(":", 1)
        d = json.loads(Path(res).read_text())
        for cid, v in d["by_id"].items():
            wav = Path(audio) / f"{cid}.wav"
            if v.get("rating") is None or not wav.exists():
                continue
            names.append(cid)
            rows.append(vec(cached_features(wav, Path(audio) / "original.wav", cache)))
            ys.append(float(v["rating"]))
    return names, np.array(rows), np.array(ys)


def fit(rounds, alphas=(0.1, 1, 3, 10, 30, 100), out=MODEL_PATH, cache_path=CACHE_PATH, log=print):
    cache = load_cache(cache_path)
    names, X, y = collect(rounds, cache)
    save_cache(cache, cache_path)
    log(f"{len(y)} rated candidates")
    for k, col in enumerate(FEATURES):
        log(f"  {col:16s} spearman vs rating {spearmanr(X[:, k], y)[0]:+.2f}")
    results = {a: loo(X, y, a) for a in alphas}
    for a, (_, rho) in results.items():
        log(f"  ridge alpha={a:<6} leave-one-out spearman {rho:+.2f}")
    log(f"  baseline mean-only leave-one-out spearman: 0.00 by construction")
    best = max(results, key=lambda a: results[a][1])
    model = ridge(X, y, best)
    model.update(alpha=best, loo_spearman=results[best][1], n=len(y), features=FEATURES, version=CACHE_VERSION)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(model, indent=1))
    log(f"saved {out} (alpha {best}; the best alpha was picked on the same LOO, so its rho is a bit optimistic)")
    return model, names, y, results[best][0]


def score(candidate_wav, original_wav, model=None, cache=None):
    """Predicted rating, higher is better. For ranking and pruning only."""
    if model is None:
        model = json.loads(Path(MODEL_PATH).read_text())
    cache = {} if cache is None else cache
    return float(predict(model, vec(cached_features(candidate_wav, original_wav, cache))[None])[0])


def rank(directory, original, model=None, cache_path=CACHE_PATH):
    model = model or json.loads(Path(MODEL_PATH).read_text())
    cache = load_cache(cache_path)
    out = []
    for w in sorted(Path(directory).glob("*.wav")):
        if w.resolve() == Path(original).resolve() or w.name == "original.wav":
            continue
        out.append((score(w, original, model, cache), w.name))
    save_cache(cache, cache_path)
    return sorted(out, reverse=True)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fit")
    f.add_argument("--round", action="append", required=True, help="RESULTS.json:AUDIO_DIR (repeat)")
    r = sub.add_parser("rank")
    r.add_argument("directory")
    r.add_argument("--original", help="default: DIRECTORY/original.wav")
    a = p.parse_args(argv)
    if a.cmd == "fit":
        fit(a.round)
    else:
        for s, n in rank(a.directory, a.original or Path(a.directory) / "original.wav"):
            print(f"{s:5.2f}  {n}")


if __name__ == "__main__":
    sys.exit(main())
