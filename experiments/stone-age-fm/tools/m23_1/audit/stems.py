"""Demucs stems of sabgm_t0 aligned to the Marinas clip (proxy per-instrument references; stems leak)."""
from scipy import signal
from .common import *

STEM_DIR = ROOT / "scratch/stems/sabgm_t0"
# which Demucs stem is the reference for each lab instrument (hypothesis; stems of synth game music bleed)
MAP = {"bass": ["bass"], "drum": ["drums"], "woodblock": ["drums"], "tone": ["other"], "flute": ["other", "vocals"]}


def load_stem(name):
    sr, x = wavfile.read(STEM_DIR / f"{name}.wav")
    return x.astype(np.float64).mean(1) / 32768


def aligned(ref, nominal=0.08943, search=0.3):
    names = ["bass", "drums", "other", "vocals"]
    st = {n: load_stem(n) for n in names}
    full = sum(st.values())
    i0 = int(nominal * SR); w = int(search * SR); n = len(ref)
    seg = full[max(0, i0 - w):i0 + n + w]
    c = signal.fftconvolve(seg, ref[::-1], mode="valid")
    lag = int(np.argmax(c)) - (i0 - max(0, i0 - w))
    off = i0 + lag
    sc = {k: v[off:off + n] for k, v in st.items()}
    corr = float(np.corrcoef(sum(sc.values()), ref[:len(sc["bass"])])[0, 1])
    return sc, off / SR, corr
