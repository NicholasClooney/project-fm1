"""Write G solo stems and a new short melody (not in the original) from saved params. Score+params+seed only."""
import json, sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from .events import Note, Score
from .marinas_score import marinas_score
from .params import TimbreParams
from .render import Renderer, SR


def wr(p, y):
    wavfile.write(p, SR, (32767 * np.clip(y / max(1e-9, abs(y).max()) * .8, -1, 1)).astype("int16"))


def main(out: Path, cfg="G_all", seed=98):
    out.mkdir(exist_ok=True, parents=True)
    pr = TimbreParams(json.loads((out / "results" / f"{cfg}.json").read_text())["params"]["values"],
                      json.loads((out / "results" / f"{cfg}.json").read_text())["params"]["gains"])
    r = Renderer(); sc = marinas_score()
    for inst in ["bass", "drum", "woodblock", "tone", "flute"]:
        s = sc.for_instrument(inst)
        wr(out / f"stem_{inst}.wav", r.mix(r.components(s, pr, None, seed, only={inst}), pr, round(s.length * SR)))
    # new 4-bar melody across range: flute line over bass, drum and woodblock pattern
    q = 60 / 98; n = []
    for i, p in enumerate([60, 64, 67, 72, 76, 79, 84, 79, 76, 72, 67, 64, 55, 52, 48, 43]):
        n.append(Note("flute", p, .3 + i * q, q * .9, .5 + .3 * (i % 3 == 0)))
        n.append(Note("bass", 31 + [0, 0, 5, 7][i % 4], .3 + i * q, .12, .25))
        n.append(Note("drum", 45 + 3 * (i % 2), .3 + i * q + q / 2, .07, .2 + .1 * (i % 2)))
        n.append(Note("woodblock", 70 + 8 * (i % 3), .3 + i * q, .05, .06 * (1 + i % 2)))
    ns = Score(tuple(n), .3 + 17 * q)
    wr(out / "new_melody.wav", r.render(ns, pr, None, seed))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
