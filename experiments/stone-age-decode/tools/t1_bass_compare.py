"""Compare two renders of t1's FM1 bass note by note: level, overtones 1 to 3, onset, scoop.

    python -I tools/t1_bass_compare.py <a.wav> <b.wav> <t1_notes13.mid>

Prints the whole-file difference, then per bar-start note the difference
b minus a. Both files are synthesized bass alone; no original track is read.
"""
import sys
from pathlib import Path

import numpy as np
import scipy.signal as ss
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I drops the script folder
from t1_bass_from_syx import SR, is_bar_start_bass, read_notes

SCOOP_MS = (20, 50, 100, 200)


def load(path):
    x, sr = sf.read(path)
    assert sr == SR, path
    return x.mean(1) if x.ndim > 1 else x


def db(v):
    return 20 * np.log10(max(float(v), 1e-12))


def pitch_and_envelope(x, f0):
    """Pitch in semitones against f0, and envelope, of the fundamental's band."""
    sos = ss.butter(4, [f0 * 0.6 / (SR / 2), f0 * 1.3 / (SR / 2)], btype="band", output="sos")
    a = ss.hilbert(ss.sosfiltfilt(sos, x))
    hz = np.gradient(np.unwrap(np.angle(a))) * SR / (2 * np.pi)
    return 12 * np.log2(np.maximum(hz, 20) / f0), np.abs(a)


def measure(x, note):
    """One note: rms, overtone levels, onset time and pitch during the scoop."""
    f0 = 440 * 2 ** ((note["note"] - 69) / 12)
    seg = x[note["start"]:note["start"] + int((note["seconds"] + 0.1) * SR)]
    a, b = int(0.25 * SR), int(0.25 * SR) + 8192  # after the scoop has settled
    spec = np.abs(np.fft.rfft(seg[a:b] * np.hanning(b - a), 4 * (b - a)))
    freq = np.fft.rfftfreq(4 * (b - a), 1 / SR)
    harm = [db(spec[(freq > h * f0 * 0.96) & (freq < h * f0 * 1.04)].max()) for h in (1, 2, 3)]
    env = np.abs(ss.hilbert(seg))
    onset = np.argmax(env > 0.1 * env.max()) / SR * 1000
    st, _ = pitch_and_envelope(seg, f0)
    scoop = [float(st[int(ms / 1000 * SR)]) for ms in SCOOP_MS]
    return dict(rms=db(np.sqrt((seg ** 2).mean())), harm=harm, onset=onset, scoop=scoop)


def main():
    a, b = load(sys.argv[1]), load(sys.argv[2])
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    lag = int(np.argmax(ss.correlate(b[:SR * 30], a[:SR * 30], "full", "fft"))) - (SR * 30 - 1)
    diff = b - a
    print(f"whole file: rms a {db(np.sqrt((a**2).mean())):.2f} dBFS, b {db(np.sqrt((b**2).mean())):.2f} dBFS, "
          f"lag {lag} samples, difference {db(np.sqrt((diff**2).sum() / (a**2).sum())):.1f} dB below a, "
          f"largest sample difference {np.abs(diff).max():.5f}")
    notes = [nt for nt in read_notes(sys.argv[3]) if is_bar_start_bass(nt)]
    print("bar note | rms dB a, b-a | overtones 1-3 dB (a) | b-a | onset ms a, b-a | "
          f"pitch st at {SCOOP_MS} ms (a) | largest b-a")
    worst = dict(rms=0.0, harm=0.0, onset=0.0, scoop=0.0)
    for nt in notes:
        ma, mb = measure(a, nt), measure(b, nt)
        d = dict(rms=mb["rms"] - ma["rms"], harm=np.subtract(mb["harm"], ma["harm"]),
                 onset=mb["onset"] - ma["onset"], scoop=np.subtract(mb["scoop"], ma["scoop"]))
        for k in worst:
            worst[k] = max(worst[k], float(np.abs(d[k]).max()))
        rel = [h - ma["harm"][0] for h in ma["harm"]]
        print(f"{nt['tick'] // 1920 + 1:3d} {nt['note']:3d} | {ma['rms']:6.2f} {d['rms']:+.3f} | "
              f"{rel[0]:.1f} {rel[1]:+.1f} {rel[2]:+.1f} | {' '.join(f'{v:+.3f}' for v in d['harm'])} | "
              f"{ma['onset']:.2f} {d['onset']:+.3f} | {' '.join(f'{v:+.2f}' for v in ma['scoop'])} | "
              f"{np.abs(d['scoop']).max():.4f}")
    print("largest note difference: " + ", ".join(
        f"{k} {v:.4f} {u}" for (k, v), u in zip(worst.items(), ("dB", "dB", "ms", "semitones"))))


if __name__ == "__main__":
    main()
