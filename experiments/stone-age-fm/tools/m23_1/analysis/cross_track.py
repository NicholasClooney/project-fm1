"""Search every track in bgm80 for the first-hit click (>300 Hz) at several speed ratios."""
import glob, json
from .common import *
from .xcorr import ncc, peaks
from .resample_match import band
from scipy.signal import resample



def main():
    sr_, tpl = wavfile.read(os.path.join(OUT, "first_hit", "hit1_click_above300_avg_of_replays_extracted.wav"))
    tpl = tpl.astype(float)/32768; tpl = tpl.mean(1) if tpl.ndim > 1 else tpl
    tpl = tpl[int(0.012*SR):int(0.075*SR)]
    ratios = [0.5, 0.63, 0.8, 0.9, 1.0, 1.12, 1.26, 1.6, 2.0]
    rows = {}
    for f in sorted(glob.glob(os.path.join(BGM, "*.wav"))):
        nm = os.path.basename(f)
        x = band(load(nm, 40).mean(1), 300, None)
        best = (0, 0, 0)
        for r in ratios:
            t2 = resample(tpl, int(len(tpl)/r))
            c = ncc(x, t2); i = int(np.argmax(c))
            if c[i] > best[0]: best = (float(c[i]), i/SR, r)
        n_hits = {}
        for r in ratios:
            t2 = resample(tpl, int(len(tpl)/r)); c = ncc(x, t2)
            n_hits[r] = len(peaks(c, 0.8, len(t2)))
        rows[nm] = {"best_ncc": round(best[0], 3), "t": round(best[1], 3), "ratio": best[2], "hits_ncc>=0.8_by_ratio": n_hits}
        print(nm, rows[nm]["best_ncc"], "t=%.2f r=%.2f" % (best[1], best[2]), {k: v for k, v in n_hits.items() if v})
    json.dump(rows, open(os.path.join(OUT, "cross_track_click.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
