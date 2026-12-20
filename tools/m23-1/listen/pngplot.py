"""Tiny PNG plotting with numpy and zlib only (no matplotlib in the lab venv). No text: axes are described in LISTEN.md."""
import struct
import zlib

import numpy as np

BG, FG, GRID = (255, 255, 255), (20, 20, 20), (215, 215, 215)
COLORS = [(200, 40, 40), (30, 90, 200), (20, 150, 70), (200, 130, 0), (130, 40, 160), (0, 150, 160)]


def write_png(path, img):
    """Write an (h, w, 3) uint8 array as PNG."""
    h, w, _ = img.shape
    raw = b"".join(b"\x00" + img[y].tobytes() for y in range(h))

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def canvas(w, h):
    return np.full((h, w, 3), BG, dtype=np.uint8)


def line(img, x0, y0, x1, y1, color):
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    xs = np.linspace(x0, x1, n).round().astype(int)
    ys = np.linspace(y0, y1, n).round().astype(int)
    ok = (xs >= 0) & (xs < img.shape[1]) & (ys >= 0) & (ys < img.shape[0])
    img[ys[ok], xs[ok]] = color


def grid(img, x_ticks, y_ticks):
    """x_ticks, y_ticks: pixel positions of light gridlines."""
    for x in x_ticks:
        img[:, int(x)] = GRID
    for y in y_ticks:
        img[int(y), :] = GRID


def waveform_png(path, x, rate, seconds_per_tick=1.0, w=1200, h=200):
    """Min/max waveform, time grid every seconds_per_tick, zero line grey."""
    img = canvas(w, h)
    n = len(x)
    peak = max(float(np.abs(x).max()), 1e-9)
    grid(img, [i * seconds_per_tick * rate / n * w for i in range(int(n / rate / seconds_per_tick) + 1) if i * seconds_per_tick * rate < n], [h // 2])
    edges = np.linspace(0, n, w + 1).astype(int)
    for c in range(w):
        seg = x[edges[c]:max(edges[c + 1], edges[c] + 1)]
        y0 = int((1 - seg.max() / peak) * (h / 2 - 2)) + 1
        y1 = int((1 - seg.min() / peak) * (h / 2 - 2)) + 1 + h // 2 - h // 2
        y0 = int(h / 2 - seg.max() / peak * (h / 2 - 2))
        y1 = int(h / 2 - seg.min() / peak * (h / 2 - 2))
        img[min(y0, y1):max(y0, y1) + 1, c] = COLORS[1]
    write_png(path, img)


def stft_db(x, rate, win=1024, hop=256):
    """Magnitude STFT in dB relative to its max, shape (freq, frames)."""
    w = np.hanning(win)
    x = np.pad(x, (win // 2, win // 2))
    frames = 1 + (len(x) - win) // hop
    idx = np.arange(win)[None, :] + hop * np.arange(frames)[:, None]
    mag = np.abs(np.fft.rfft(x[idx] * w, axis=1)).T
    return 20 * np.log10(np.maximum(mag, 1e-9) / max(mag.max(), 1e-9)), np.fft.rfftfreq(win, 1 / rate), hop / rate


def _heat(v):
    """0..1 -> dark blue / magenta / yellow / white ramp."""
    stops = np.array([[0, 0, 40], [90, 0, 140], [220, 60, 60], [255, 220, 80], [255, 255, 255]], dtype=float)
    pos = np.clip(v, 0, 1) * (len(stops) - 1)
    i = np.minimum(pos.astype(int), len(stops) - 2)
    f = (pos - i)[..., None]
    return (stops[i] * (1 - f) + stops[i + 1] * f).astype(np.uint8)


def spectrogram_png(path, x, rate, fmax=3000, floor_db=-70, win=1024, hop=256, w=1200, h=400, log=True):
    """Heatmap with log frequency axis (50 Hz..fmax). Grey ticks at 100, 300, 1000 Hz and each second."""
    db, freqs, dt = stft_db(x, rate, win, hop)
    rows = np.geomspace(50, fmax, h) if log else np.linspace(0, fmax, h)
    cols = np.linspace(0, db.shape[1] - 1, w).round().astype(int)
    fi = np.searchsorted(freqs, rows).clip(0, len(freqs) - 1)
    img = _heat((db[fi][:, cols] - floor_db) / -floor_db)[::-1].copy()
    ys = [h - 1 - int(np.searchsorted(rows, f)) for f in (100, 300, 1000) if f < fmax]
    for y in ys:
        img[y, ::4] = (255, 255, 255)
    total = db.shape[1] * dt
    for s in range(int(total) + 1):
        img[:, min(int(s / total * w), w - 1)][::4] = (255, 255, 255)
    write_png(path, img)


def tracks_png(path, series, t_max, y_min, y_max, w=1200, h=400, x_tick=0.02):
    """Line plot. series: list of (times, values) drawn in COLORS order; grid every x_tick s and every 10 y units."""
    img = canvas(w, h)
    grid(img, [t / t_max * (w - 1) for t in np.arange(0, t_max, x_tick)],
         [(1 - (v - y_min) / (y_max - y_min)) * (h - 1) for v in np.arange(np.ceil(y_min / 10) * 10, y_max, 10)])
    for k, (t, v) in enumerate(series):
        px = np.asarray(t) / t_max * (w - 1)
        py = (1 - (np.clip(v, y_min, y_max) - y_min) / (y_max - y_min)) * (h - 1)
        for i in range(len(px) - 1):
            line(img, px[i], py[i], px[i + 1], py[i + 1], COLORS[k % len(COLORS)])
    write_png(path, img)
