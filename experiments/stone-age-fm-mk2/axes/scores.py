"""Four separate scores of an FM layer against the Demucs 'other' stem (lower is closer, 0 = same).

notes   pitch-class and onset match against the stem (cheap proxy used inside the search); the real
        transcription match (basic-pitch on the layer vs the stem's transcription) is axes.transcribe.
timbre  per-note spectral SHAPE (48 log bands, each note's mean level removed) vs the stem, only on
        notes where the stem is exposed (stem above the rest of the mix in the note's partials).
space   blind RT60 estimate and tail depth of the >1 kHz envelope, both measured the same way on the
        layer and on the stem.
level   energy above 1 kHz inside the note spans, in dB against the stem (signed; the score is abs).
They rank candidates. They are not quality and not a "% restored"; only the user's ears say that.
"""
import numpy as np
from scipy.signal import stft

from candidates import build as b
from candidates import search as s
from candidates import space as sp

AXES = ("notes", "timbre", "space", "level")
NFFT, HOP = 2048, 512
ENV_HOP = 256
MIN_EXPOSED = 5
EXPOSE_DB = 3.0       # stem over the rest of the mix, in the note's partial bins
SHAPE_RANGE_DB = 40.0  # bands further than this below the note's own peak band are ignored
SPACE_TAIL_DB = 6.0    # dB of tail depth that weighs as much as a doubling of the RT60


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def spec_db(x):
    """frames x 48 bands of dB (power, NFFT 2048) and frame times."""
    f, t, z = stft(x, b.SR, nperseg=NFFT, noverlap=NFFT - HOP)
    p = (np.abs(z) ** 2).T
    return 10 * np.log10(p @ BANDS.T + 1e-10), t, p


BANDS = s.band_matrix(NFFT)
FREQS = np.fft.rfftfreq(NFFT, 1 / b.SR)


def partial_bins(midi, n=3):
    k = [int(round(midi_hz(midi) * h * NFFT / b.SR)) for h in range(1, n + 1)]
    return sorted({j + d for j in k for d in (-1, 0, 1) if 0 <= j + d < len(FREQS)})


def note_frames(t, note):
    """Frame index slice of a note's steady part: 50 ms after the onset to 0.6 s or the note end."""
    a = note["start_s"] + 0.05
    e = note["start_s"] + max(0.1, min(note["dur_s"], 0.6))
    idx = np.nonzero((t >= a) & (t <= e))[0]
    return idx


def envelope_db(x):
    """Frame level (dB) of the >1 kHz part of x."""
    spec = np.fft.rfft(x)
    spec[np.fft.rfftfreq(len(x), 1 / b.SR) < sp.HI_HZ] = 0
    y = np.fft.irfft(spec, len(x))
    n = len(y) // ENV_HOP
    rms = np.sqrt((y[:n * ENV_HOP].reshape(n, ENV_HOP) ** 2).mean(1))
    return 20 * np.log10(rms + 1e-9)


def decay_stats(x, min_run_s=0.1, min_drop_db=4.0):
    """(rt60 s, tail depth dB) from the >1 kHz envelope, no notes needed.

    rt60: median over falling runs (smoothed envelope, at least min_run_s long and min_drop_db deep)
    of 60 / slope. tail depth: median level minus the 10th percentile level, in dB.
    Returns rt60 = nan if there is no falling run."""
    env = envelope_db(x)
    sm = np.convolve(env, np.ones(3) / 3, mode="same")
    fall = np.diff(sm) < -0.05
    rts, i, hop_s = [], 0, ENV_HOP / b.SR
    while i < len(fall):
        if not fall[i]:
            i += 1
            continue
        j = i
        while j < len(fall) and fall[j]:
            j += 1
        if (j - i) * hop_s >= min_run_s and sm[i] - sm[j] >= min_drop_db:
            slope = np.polyfit(np.arange(i, j + 1) * hop_s, sm[i:j + 1], 1)[0]  # dB per s, negative
            rts.append(min(60.0 / -slope, 20.0))
        i = j
    depth = float(np.median(env) - np.percentile(env, 10))
    return (float(np.median(rts)) if rts else float("nan")), depth


class Target:
    """Everything about the stem that the four scores compare against, computed once."""

    def __init__(self, stem, notes, rest=None):
        """stem: 'other' stem window, (b.N,) mono or (2, b.N) L/R. notes: [{start_s, dur_s, midi, vel}].
        rest: the mix without the stem (original minus stem, same shape), for the exposure test; None = all exposed.
        Notes, timbre and level use the mid channel; space also uses the side channel (stereo only)."""
        self.notes = notes
        self.stereo = np.ndim(stem) == 2
        self.width = width_stats(stem) if self.stereo else None
        stem = mid(stem)
        rest = mid(rest) if rest is not None else None
        self.db, self.t, p = spec_db(stem)
        rest_p = spec_db(rest)[2] if rest is not None else None
        self.shapes, self.valid, self.exposed = [], [], []
        for n in notes:
            idx = note_frames(self.t, n)
            if len(idx) == 0:
                self.shapes.append(None), self.valid.append(None), self.exposed.append(False)
                continue
            v, ok = shape(self.db[idx])
            bins = partial_bins(n["midi"])
            expo = True
            if rest_p is not None:
                es, er = p[idx][:, bins].sum(), rest_p[idx][:, bins].sum() + 1e-12
                expo = 10 * np.log10(es / er + 1e-12) >= EXPOSE_DB
            self.shapes.append(v), self.valid.append(ok), self.exposed.append(bool(expo))
        if sum(self.exposed) < MIN_EXPOSED:  # too busy a window: use every note that has frames
            self.exposed = [v is not None for v in self.shapes]
            self.fallback = True
        else:
            self.fallback = False
        self.chroma = s.chroma(spec_power4096(stem))
        self.onset = onset_curve(stem)
        self.mask = sp.note_mask(to_ticks(notes), b.N)
        self.hi = sp.hi_energy(stem, mask=self.mask)
        self.rt60, self.depth = decay_stats(stem)


def shape(db_frames):
    """Mean band dB over frames with its mean removed; bands within SHAPE_RANGE_DB of the peak are valid."""
    m = 10 * np.log10(np.mean(10 ** (db_frames / 10), axis=0) + 1e-12)
    ok = m > m.max() - SHAPE_RANGE_DB
    return m - m[ok].mean(), ok


def mid(x):
    return x.mean(0) if np.ndim(x) == 2 else x


def width_stats(lr):
    """Stereo width of a (2, n) signal: side over mid energy above 1 kHz (dB), the same over the whole band,
    and the zero-lag L/R correlation. 0 dB side/mid = fully wide; very negative = mono."""
    left, right = lr
    m, sd = (left + right) / 2, (left - right) / 2
    db = lambda a, c: float(10 * np.log10((a + 1e-12) / (c + 1e-12)))
    return dict(side_hi_db=db(sp.hi_energy(sd), sp.hi_energy(m)), side_db=db(np.sum(sd ** 2), np.sum(m ** 2)),
                corr=float(np.corrcoef(left, right)[0, 1]) if np.std(left) > 0 and np.std(right) > 0 else 1.0)


def spec_power4096(x):
    _, _, z = stft(x, b.SR, nperseg=4096, noverlap=4096 * 3 // 4)
    return (np.abs(z) ** 2).T


def onset_curve(x):
    sp1024 = s.spectra(x)[1024] @ BANDS_1024.T
    db = 10 * np.log10(sp1024 + 1e-10)
    return np.maximum(np.diff(db, axis=0), 0).sum(1)


BANDS_1024 = s.band_matrix(1024)


def to_ticks(notes):
    k = b.TICKS_PER_SEC
    return sorted((round(n["start_s"] * k), int(n["midi"]), round(n["dur_s"] * k), int(n["vel"])) for n in notes)


def score_notes(t, x):
    x = mid(x)
    ch = s.chroma(spec_power4096(x))
    k = min(len(ch), len(t.chroma))
    cos = float((ch[:k] * t.chroma[:k]).sum(1).mean())
    on = onset_curve(x)
    k = min(len(on), len(t.onset))
    oc = float(np.corrcoef(on[:k], t.onset[:k])[0, 1])
    return (1 - cos) + (1 - oc), dict(chroma_cos=cos, onset_corr=oc)


def score_timbre(t, x):
    x = mid(x)
    db, _, _ = spec_db(x)
    d = []
    for n, v0, ok, expo in zip(t.notes, t.shapes, t.valid, t.exposed):
        if not expo:
            continue
        idx = note_frames(t.t, n)
        v, _ = shape(db[idx])
        v = v - v[ok].mean()  # remove the layer's level over the same bands
        d.append(np.abs(v[ok] - v0[ok]).mean())
    return float(np.mean(d)) if d else float("nan"), dict(n_exposed=len(d), fallback=t.fallback)


def score_space(t, x):
    """RT60 (octaves) + tail depth (6 dB = 1) on the mid channel; for stereo also the side level above 1 kHz
    (6 dB = 1) and the inter-channel correlation (0.25 = 1)."""
    w = width_stats(x) if t.stereo and np.ndim(x) == 2 else None
    x = mid(x)
    rt, depth = decay_stats(x)
    if np.isnan(rt) and np.isnan(t.rt60):
        rt_term = 0.0  # neither has a falling run
    elif np.isnan(rt) or np.isnan(t.rt60):
        rt_term = 2.0
    else:
        rt_term = abs(np.log2(max(rt, 0.02) / max(t.rt60, 0.02)))
    tail_term = abs(depth - t.depth) / SPACE_TAIL_DB
    det = dict(rt60=rt, rt60_stem=t.rt60, tail_depth_db=depth, tail_depth_stem_db=t.depth)
    side_term = 0.0
    if t.stereo:
        w = w or dict(side_hi_db=-60.0, corr=1.0)  # a mono layer against a stereo stem: no side at all
        side_term = abs(w["side_hi_db"] - t.width["side_hi_db"]) / SPACE_TAIL_DB + abs(w["corr"] - t.width["corr"]) / 0.25
        det.update(side_hi_db=w["side_hi_db"], side_hi_stem_db=t.width["side_hi_db"], corr=w["corr"], corr_stem=t.width["corr"])
    return float(rt_term + tail_term + side_term), det


def level_db(t, x):
    x = mid(x)
    return float(10 * np.log10((sp.hi_energy(x, mask=t.mask) + 1e-12) / (t.hi + 1e-12)))


def score_level(t, x):
    d = level_db(t, x)
    return abs(d), dict(level_db=d)


def score_all(t, x):
    """Layer x (after space and gain, the thing the listener hears) -> {axis: value} plus details."""
    out, det = {}, {}
    for name, fn in (("notes", score_notes), ("timbre", score_timbre), ("space", score_space), ("level", score_level)):
        out[name], d = fn(t, x)
        det.update(d)
    return out, det
