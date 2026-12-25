"""Count the hits of t1's sample drum layer against the original, band by band and bar by bar.

    python -I tools/t1_sample_onsets.py <original.wav> <kit.json> <notes.json> [out.json]
    python -I tools/t1_sample_onsets.py candidates <out.json> <notes.json> <extra_strikes.json>

The second form turns the missing hits into strikes to offer to the level fit
(`t1_sample_drums.py notes --extra`), which leaves out those that do not help.

A hit is a peak of the spectral flux inside a band. Both sides are measured
on the original's scale, so a hit that is there but far too quiet counts as
missing. Only the drum-only bars are compared: elsewhere the pitched parts
add hits of their own. The count depends on the threshold: read it as about
3 hits either way per two bars, and listen before trusting it.
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t1_sample_drums as drums

SR = drums.SR
HOP = 256
LAG = 3  # frames a rise is measured over
FLOOR = 0.12  # a hit rises by at least this share of the full scale
NEAR = 0.045  # seconds two hits may lie apart and still be the same hit
ALONE = 0.05  # seconds around a hit in which it must be the largest rise
BANDS = ((30, 88), (30, 260), (200, 800), (330, 3300), (1500, 11000), (7000, 11000))  # the kit's sounds lie in these
FULL = float(np.log1p(100.0))


def magnitudes(x, lo, hi):
    """Magnitude spectrogram of mono x inside a band; the low end gets a longer window."""
    nfft = 4096 if hi < 200 else 2048
    f, _, z = signal.stft(x, SR, nperseg=nfft, noverlap=nfft - HOP, boundary="zeros", padded=False)
    return np.abs(z[(f >= lo) & (f <= min(hi, 10800))])


def onsets(x, lo, hi, scale=None):
    """[(sample position, strength 0..1)] of the hits of mono x in a band, and the scale used.
    scale: the largest magnitude of the reference, so that two signals are judged alike."""
    lead = 16 * HOP  # silence in front, so that a hit on the first sample is a rise too
    m = magnitudes(np.concatenate([np.zeros(lead), x]), lo, hi)
    scale = float(m.max()) if scale is None else scale
    if scale <= 0:
        return [], scale
    c = np.log1p(100 * m / scale)
    rise = np.concatenate([np.zeros(LAG), np.maximum(c[:, LAG:] - c[:, :-LAG], 0).mean(axis=0)]) / FULL
    w = int(ALONE * SR / HOP)
    out = []
    for t in range(1, len(rise)):
        if rise[t] >= FLOOR and rise[t] == rise[max(0, t - w):t + w + 1].max():
            out.append((max(0, t * HOP - LAG * HOP // 2 - lead), round(float(rise[t]), 2)))
    return out, scale


def place(pos):
    """(bar, step, milliseconds after that step) of a sample position: the nearest step at or before it,
    or the next one when the hit is within 30 ms of it."""
    bar = min(drums.BARS, pos // drums.BAR + 1)
    inside = pos - (bar - 1) * drums.BAR
    starts = [drums.step_pos(s) for s in range(16)] + [drums.BAR]
    step = max(s for s in range(17) if starts[s] <= inside + int(0.03 * SR))
    if step == 16:
        bar, step, inside = bar + 1, 0, inside - drums.BAR
    return bar, step, int(round((inside - starts[step % 16]) / SR * 1000))


def compare(original, ours, lo, hi, bars=drums.DRUM_ONLY):
    """Hits of two mono signals in a band, per bar: {bar: dict(original, ours, missing, extra)}.
    missing: hits of the original that ours lacks; extra: the reverse. Each as (bar, step, ms late, strength)."""
    a, scale = onsets(original, lo, hi)
    b, _ = onsets(ours, lo, hi, scale)
    near = int(NEAR * SR)

    def lacking(xs, ys):
        return [(p, s) for p, s in xs if not any(abs(p - q) <= near for q, _ in ys)]

    out = {bar: dict(original=0, ours=0, missing=[], extra=[]) for bar in bars}
    for key, hits in (("original", a), ("ours", b)):
        for p, _ in hits:
            bar = place(p)[0]
            if bar in out:
                out[bar][key] += 1
    for key, hits in (("missing", lacking(a, b)), ("extra", lacking(b, a))):
        for p, s in hits:
            bar, step, late = place(p)
            if bar in out:
                out[bar][key].append((bar, step, late, s))
    return out


def report(original, layer, bands=BANDS):
    """compare() for every band: {(lo, hi): {bar: ...}}."""
    n = min(len(original), len(layer))
    return {band: compare(original[:n], layer[:n], *band) for band in bands}


LATE = (70, 115)  # ms after a step: a second stroke, played by the kit's late voices
# band -> voices offered for a missing hit on a step: (bars 1-20, bars 21-28)
OFFER = {(30, 88): (["kick"], ["kick"]),
         (30, 260): (["low"], ["low"]),
         (200, 800): (["conga", "tomd"], ["adrum", "cdrum"]),
         (330, 3300): (["ringa", "slap"], ["ringa", "slap"]),
         (1500, 11000): (["hat"], ["shaker", "hat"]),
         (7000, 11000): (["hat"], ["hat2"])}
LATE_VOICES = ["latelow", "latedrum", "lateslap", "latehat"]  # a late stroke is offered all of them, whatever its band
SPREAD = ((range(1, 5), range(1, 21)), (range(21, 29), range(21, 29)))  # bars measured -> bars of the same loop


def candidates(result, notes):
    """Strikes to offer for the missing hits: [dict(bar, step, voice)].
    A hit missing on the same step in at least half of the measured bars of one parity is offered,
    with the voices of its band, in every bar of that parity of the loop, where no such note exists."""
    have = {(n["bar"], n["step"], n["voice"]) for n in notes}
    out = set()
    for band, bars in result.items():
        for measured, loop in SPREAD:
            for parity in (0, 1):
                seen = {}
                group = [b for b in measured if b % 2 == parity and b in bars]
                for b in group:
                    for _, step, late, _ in bars[b]["missing"]:
                        kind = "late" if LATE[0] <= late <= LATE[1] else "step" if late <= 30 else None
                        if kind:
                            seen.setdefault((step, kind), set()).add(b)
                for (step, kind), where in seen.items():
                    if 2 * len(where) < len(group):
                        continue
                    voices = LATE_VOICES if kind == "late" else OFFER[band][0 if loop[-1] <= 20 else 1]
                    for b in loop:
                        if b % 2 == parity:
                            out.update((b, step, v) for v in voices if (b, step, v) not in have)
    return [dict(bar=b, step=s, voice=v) for b, s, v in sorted(out)]


def main(argv):
    import soundfile as sf
    if len(argv) == 5 and argv[1] == "candidates":
        raw = json.loads(Path(argv[2]).read_text())
        result = {tuple(int(x) for x in k.split("-")): {int(b): v for b, v in bars.items()} for k, bars in raw.items()}
        strikes = candidates(result, drums.load_notes(argv[3]))
        text = json.dumps(dict(track="t1", source="hits the onset comparison found missing; offered to the level fit, "
                               "which keeps only those that bring the layer closer to the drum target", strikes=strikes), indent=1)
        import re
        text = re.sub(r"\{\s+([^{}]+?)\s+\}", lambda m: "{" + re.sub(r"\s*\n\s*", " ", m.group(1)) + "}", text)
        Path(argv[4]).write_text(text + "\n")
        count = {}
        for s in strikes:
            count[s["voice"]] = count.get(s["voice"], 0) + 1
        print(len(strikes), "strikes offered:", ", ".join("%s %d" % kv for kv in sorted(count.items())))
        return
    if len(argv) not in (4, 5):
        sys.exit(__doc__)
    original, sr = sf.read(argv[1])
    assert sr == SR, "original must be 44.1 kHz"
    kit = drums.Kit(argv[2])
    layer = kit.layer(drums.load_notes(argv[3]), drums.BARS * drums.BAR + SR)
    result = report(original.mean(axis=1), layer.mean(axis=1))
    for (lo, hi), bars in result.items():
        print("%d-%d Hz: original %d hits, ours %d, missing %d, extra %d" % (
            lo, hi, sum(b["original"] for b in bars.values()), sum(b["ours"] for b in bars.values()),
            sum(len(b["missing"]) for b in bars.values()), sum(len(b["extra"]) for b in bars.values())))
        for bar, b in bars.items():
            print("  bar %2d: %2d | %2d  missing %s  extra %s" % (
                bar, b["original"], b["ours"], " ".join("s%d%+d" % h[1:3] for h in b["missing"]) or "-",
                " ".join("s%d%+d" % h[1:3] for h in b["extra"]) or "-"))
    if len(argv) == 5:
        Path(argv[4]).write_text(json.dumps({"%d-%d" % k: v for k, v in result.items()}, indent=1) + "\n")


if __name__ == "__main__":
    main(sys.argv)
