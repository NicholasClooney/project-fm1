"""Score t0 renders per section with the handover scorer (tone2.py), and fit levels.

Usage, from experiments/stone-age-decode:

    scratch/venv/bin/python -I tools/t0_v3_score.py score <originals dir> <render.wav> [more.wav]
    scratch/venv/bin/python -I tools/t0_v3_score.py fit <originals dir> <lossless sabgm_t0.wav> <section> '<json [[setting, [values]], ...]>' [rounds]

<originals dir> holds the ten `sabgm_*.wav` at 44.1 kHz. Higher is closer: 100% is
the original against its own repeated bars, 0% the original against other tracks,
and the original itself scores about 135%. `fit`
tries one setting at a time on the v3 render and prints the best values; it
does not write settings.json. Let it set only `*_gain` and `*_send`: the score
does not hear what the user hears.
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "handover" / "scripts"))
import tone2  # noqa: E402  (handover scorer; only its path-free functions are used)

BAR = 107980
PAIRS = [(5, 8, 9, 12), (13, 16, 17, 20), (21, 24, 25, 28)]
SECTIONS = {"1-4": (1, 4), "5-12": (5, 12), "13-20": (13, 20), "21-24": (21, 24), "25-28": (25, 28),
            "21-28": (21, 28), "all": (1, 29)}


def calibrate(originals):
    """tone2.calib with the originals folder as an argument instead of a fixed path."""
    originals = Path(originals)
    o = tone2.load(str(originals / "sabgm_t0.wav"))
    Lo = tone2.logmel(o)
    bars = lambda L, a, b: L[:, int((a - 1) * BAR / 441):int(b * BAR / 441)]
    same = float(np.mean([tone2.dist(bars(Lo, a, b), bars(Lo, c, d)) for a, b, c, d in PAIRS]))
    oth = [tone2.dist(Lo, tone2.logmel(tone2.load(str(originals / f"sabgm_{n}.wav")))) for n in ("t1", "b0", "d1", "f1")]
    raw, _ = sf.read(originals / "sabgm_t0.wav")
    gain = 0.1 / float(np.sqrt((raw.mean(1) ** 2).mean()))
    return dict(Lo=Lo, bars=bars, same=same, diff=float(np.mean(oth)), gain=gain)


def score(cal, mix, sections=SECTIONS):
    mono = mix.mean(1) if mix.ndim > 1 else mix
    return tone2.score(cal["Lo"], cal["bars"], cal["same"], cal["diff"], None, mono * cal["gain"], sections)


def line(sc):
    return " | ".join(f"{k}: {v:.1f}%" for k, v in sc.items())


def main(argv):
    if len(argv) >= 4 and argv[1] == "score":
        cal = calibrate(argv[2])
        print(f"calibration: own repeat {cal['same']:.2f} dB (=100%), other tracks {cal['diff']:.2f} dB (=0%)")
        for p in argv[3:]:
            y, _ = sf.read(p)
            print(Path(p).name, line(score(cal, y)))
        return 0
    if len(argv) >= 6 and argv[1] == "fit":
        import t0_v3 as T
        import t0_v3_notes as NOTES
        cal = calibrate(argv[2])
        orig, ref = T.load_original(argv[3])
        sec = {argv[4]: SECTIONS[argv[4]]}
        P = T.load_settings()
        grid = json.loads(argv[5])
        rounds = int(argv[6]) if len(argv) > 6 else 1
        drums = T.drum_layer(orig, P)

        def run(Q):
            d = drums if all(Q.get(k) == P.get(k) for k in Q if k.startswith(("shaker", "drum_", "deep_drum"))) else T.drum_layer(orig, Q)
            mix, _ = T.mixdown(T.render(NOTES.all_notes(), Q, ref), Q, d)
            return score(cal, mix, sec)[argv[4]]

        best = run(P)
        print(f"start {best:.2f}%")
        for _ in range(rounds):
            for key, values in grid:
                for v in values:
                    Q = dict(P)
                    Q[key] = v
                    s = run(Q)
                    if s > best + 0.01:
                        best, P = s, Q
                print(f"{key} = {P.get(key)}  -> {best:.2f}%")
        return 0
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
