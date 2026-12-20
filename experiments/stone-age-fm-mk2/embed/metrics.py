"""Distances between a candidate and its original. All return a float where lower means closer.

Signal metrics take mono float arrays at SR. Embedding metrics take the cached vectors from embed.extract.
"""
import numpy as np
from scipy import signal

SR = 22050


def _mag(x, n, hop=None):
    hop = hop or n // 4
    _, _, z = signal.stft(x, nperseg=n, noverlap=n - hop, boundary=None, padded=False)
    return np.abs(z)


def _trim(a, b):
    n = min(len(a), len(b))
    return a[:n], b[:n]


def stft_sc(cand, orig):
    """Mean multi-resolution spectral convergence (FFT 512/1024/2048): the baseline."""
    c, o = _trim(cand, orig)
    return float(np.mean([np.linalg.norm(_mag(c, n) - _mag(o, n)) / (np.linalg.norm(_mag(o, n)) + 1e-9) for n in (512, 1024, 2048)]))


def stft_logmag(cand, orig):
    c, o = _trim(cand, orig)
    return float(np.mean([np.mean(np.abs(np.log(_mag(c, n) + 1e-5) - np.log(_mag(o, n) + 1e-5))) for n in (512, 1024, 2048)]))


def _mel_filters(n_mels, n_fft, sr=SR, fmin=30.0):
    mel = lambda f: 2595 * np.log10(1 + f / 700)
    inv = lambda m: 700 * (10 ** (m / 2595) - 1)
    pts = inv(np.linspace(mel(fmin), mel(sr / 2), n_mels + 2))
    freqs = np.fft.rfftfreq(n_fft, 1 / sr)
    fb = np.zeros((n_mels, len(freqs)))
    for i in range(n_mels):
        lo, mid, hi = pts[i], pts[i + 1], pts[i + 2]
        fb[i] = np.maximum(0, np.minimum((freqs - lo) / (mid - lo), (hi - freqs) / (hi - mid)))
    return fb


def logmel(x, n_mels=64, n_fft=1024):
    return np.log(_mel_filters(n_mels, n_fft) @ (_mag(x, n_fft) ** 2) + 1e-6)


def mel_l1(cand, orig):
    """Mean absolute difference of the 64-band log-mel spectrogram."""
    c, o = _trim(cand, orig)
    a, b = logmel(c), logmel(o)
    k = min(a.shape[1], b.shape[1])
    return float(np.mean(np.abs(a[:, :k] - b[:, :k])))


def mfcc(x, n=20):
    from scipy.fft import dct
    return dct(logmel(x), type=2, axis=0, norm="ortho")[1:n]


def mfcc_l2(cand, orig):
    """Mean frame distance between MFCC 1 to 19 (c0 dropped, so loudness does not count)."""
    c, o = _trim(cand, orig)
    a, b = mfcc(c), mfcc(o)
    k = min(a.shape[1], b.shape[1])
    return float(np.mean(np.linalg.norm(a[:, :k] - b[:, :k], axis=0)))


def _chroma(x, n=2048):
    mag = _mag(x, n)
    freqs = np.fft.rfftfreq(n, 1 / SR)
    ok = (freqs >= 55) & (freqs <= 2000)
    pc = np.round(12 * np.log2(freqs[ok] / 440.0)).astype(int) % 12
    out = np.zeros((12, mag.shape[1]))
    for k in range(12):
        out[k] = (mag[ok][pc == k] ** 2).sum(axis=0)
    return out


def chroma_cos(cand, orig):
    """1 minus the frame-wise pitch-class cosine, weighted by the original's energy."""
    c, o = _trim(cand, orig)
    a, b = _chroma(c), _chroma(o)
    k = min(a.shape[1], b.shape[1])
    a, b = a[:, :k], b[:, :k]
    cos = (a * b).sum(0) / (np.linalg.norm(a, axis=0) * np.linalg.norm(b, axis=0) + 1e-9)
    w = np.linalg.norm(b, axis=0)
    return float(1 - (cos * w).sum() / (w.sum() + 1e-9))


SIGNAL_METRICS = {"stft_sc": stft_sc, "stft_logmag": stft_logmag, "mel_l1": mel_l1, "mfcc_l2": mfcc_l2, "chroma_cos": chroma_cos}


def cosine_distance(a, b):
    a, b = np.asarray(a, np.float64).ravel(), np.asarray(b, np.float64).ravel()
    return float(1 - a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


def frame_cosine_distance(a, b):
    """Mean cosine distance between frames t of two (T, D) sequences, trimmed to the shorter."""
    k = min(len(a), len(b))
    a, b = np.asarray(a[:k], np.float64), np.asarray(b[:k], np.float64)
    cos = (a * b).sum(1) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1) + 1e-12)
    return float(1 - cos.mean())
