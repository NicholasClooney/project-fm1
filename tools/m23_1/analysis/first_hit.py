"""Isolate the first hit of sabgm_t0.wav.

Raw first hit  : x[0 : 0.13 s], nothing sounds before it (label: extracted).
Click layer    : >300 Hz part, averaged over aligned replays of the same PCM click (label: extracted, averaged).
Sub layer      : <300 Hz part of the raw first hit (label: separated).
"""
import json
from .common import *
from .resample_match import band
from .xcorr import ncc



def main():
    SECS = 9.0
    x = load("sabgm_t0.wav", SECS)            # stereo
    m = x.mean(1)
    hp = np.stack([band(x[:, c], 300, None) for c in (0, 1)], 1)
    lp = np.stack([band(x[:, c], None, 300) for c in (0, 1)], 1)

    A, B = int(0.014*SR), int(0.075*SR)
    tpl = band(m, 300, None)[A:B]
    c = ncc(band(m, 300, None), tpl)
    # candidate replays: found earlier at ratio 1.00 (see report); refine each by local search
    cands = [0.014, 1.855, 2.463, 4.304, 4.911, 6.753, 7.361]
    copies, info = [], []
    for t in cands:
        s0 = int(t*SR); lo, hi = max(0, s0-30), s0+31
        j = lo + int(np.argmax(c[lo:hi])); copies.append(j); info.append((round(j/SR, 4), round(float(c[j]), 3)))
    print("aligned copies (t, ncc):", info)
    W = int(0.13*SR)
    st = np.stack([hp[j-A+int(0.0)+0 : j-A+W] for j in copies if j-A >= 0 and j-A+W <= len(hp)])
    mean = st.mean(0); med = np.median(st, 0)
    first = x[:W]
    out = os.path.join(OUT, "first_hit")
    save(os.path.join(out, "hit1_raw_stereo_extracted.wav"), first)
    save(os.path.join(out, "hit1_raw_mid_extracted.wav"), first.mean(1))
    save(os.path.join(out, "hit1_sub_below300_separated.wav"), lp[:W])
    save(os.path.join(out, "hit1_click_above300_firstcopy_extracted.wav"), hp[:W])
    save(os.path.join(out, "hit1_click_above300_avg_of_replays_extracted.wav"), mean)
    save(os.path.join(out, "hit1_click_above300_median_of_replays_extracted.wav"), med)
    # pan / stats
    def rms(a): return float(np.sqrt((a**2).mean()))
    meta = {
     "hit1_start_s": 0.004, "click_onset_s": 0.016, "window_s": W/SR,
     "click_replays_s": [i[0] for i in info], "click_replay_ncc": [i[1] for i in info],
     "L_rms": rms(first[:, 0]), "R_rms": rms(first[:, 1]),
     "click_L_rms": rms(hp[:W, 0]), "click_R_rms": rms(hp[:W, 1]),
     "pairwise_ncc_of_aligned_click_copies": np.round(np.corrcoef(st.mean(2)), 2).tolist(),
     "labels": "extracted = cut from the track; separated = filtered; averaged = mean of aligned copies",
    }
    json.dump(meta, open(os.path.join(out, "first_hit.json"), "w"), indent=1)
    print(json.dumps({k: meta[k] for k in ("L_rms", "R_rms", "click_L_rms", "click_R_rms")}))
    print(np.round(np.corrcoef(st.mean(2)), 2))


if __name__ == "__main__":
    main()
