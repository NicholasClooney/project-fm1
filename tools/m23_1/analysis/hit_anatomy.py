"""Multi-resolution anatomy of the first hit: click envelope/spectrum, sub tone pitch per replay."""
import json
from .common import *
from .resample_match import band


def main():
    x = load("sabgm_t0.wav", 9.0); m = x.mean(1)
    sr_, av = wavfile.read(os.path.join(OUT, "first_hit", "hit1_click_above300_avg_of_replays_extracted.wav"))
    av = (av.astype(float)/32768).mean(1)
    out = {}
    # click envelope in 2 ms steps (rms), dB re peak
    h = int(0.002*SR); e = np.array([np.sqrt((av[i:i+h]**2).mean()) for i in range(0, len(av)-h, h)])
    edb = 20*np.log10(e/e.max()+1e-6)
    print("click env dB (2 ms steps from 0):", np.round(edb[:40]).astype(int).tolist())
    pk = int(np.argmax(e)); 
    dec = next((i for i in range(pk, len(e)) if edb[i] < -20), None)
    out["click_peak_ms"] = pk*2; out["click_minus20dB_ms"] = None if dec is None else dec*2
    # multi-resolution spectrum of click (avg)
    for n in (256, 512, 1024):
        seg = av[int(0.014*SR):int(0.014*SR)+n]*np.hanning(n)
        sp = np.abs(np.fft.rfft(seg, 4096)); fr = np.fft.rfftfreq(4096, 1/SR)
        cen = (sp*fr).sum()/sp.sum()
        cum = np.cumsum(sp**2)/np.sum(sp**2)
        out["click_win%d" % n] = {"centroid_hz": round(float(cen)), "p50_hz": round(float(fr[np.searchsorted(cum, .5)])), "p90_hz": round(float(fr[np.searchsorted(cum, .9)]))}
        print(n, out["click_win%d" % n])
    # sub tone: dominant low frequency 30-110 ms after each replay
    rep = [0.014, 1.8546, 2.463, 4.3041, 4.9113, 6.7532, 7.3607]
    subs = []
    for t in rep:
        a = int((t+0.02)*SR); n = int(0.09*SR)
        seg = band(m, None, 300)[a:a+n]*np.hanning(n)
        sp = np.abs(np.fft.rfft(seg, 16384)); fr = np.fft.rfftfreq(16384, 1/SR)
        sel = (fr > 30) & (fr < 300); f0 = fr[sel][np.argmax(sp[sel])]
        # harmonics relative
        def at(f): k = np.argmin(abs(fr-f)); return float(sp[max(0, k-3):k+4].max())
        subs.append({"t": t, "f0": round(float(f0), 1), "h2_db": round(20*np.log10(at(2*f0)/at(f0)+1e-9), 1), "h3_db": round(20*np.log10(at(3*f0)/at(f0)+1e-9), 1)})
    print(subs)
    out["sub_per_replay"] = subs
    json.dump(out, open(os.path.join(OUT, "hit_anatomy.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
