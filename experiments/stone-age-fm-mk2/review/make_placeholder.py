"""Write synthetic placeholder data (stdlib only) so the page can be built and tested before real candidates exist.

    uv run python -m review.make_placeholder [--data-dir scratch/review-demo]
"""
import argparse
import json
import math
import struct
import wave
from pathlib import Path

SR, N = 22050, 107975  # 4.897 s


def tone(freqs, shape, amp=0.3):
    out = []
    for i in range(N):
        t = i / SR
        env = 0.5 * (1 - math.cos(2 * math.pi * ((t * 2) % 1.0)))  # 2 Hz pulse so loop seams are audible
        v = sum(math.sin(2 * math.pi * f * t + shape * math.sin(2 * math.pi * f * t)) for f in freqs) / len(freqs)
        out.append(amp * env * v)
    return out


def write(path, samples):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 32767)) for s in samples))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="scratch/review-demo")
    d = Path(ap.parse_args().data_dir)
    (d / "candidates").mkdir(parents=True, exist_ok=True)
    write(d / "original.wav", tone([220, 330], 1.5))
    cands = []
    specs = [("control", [220, 330], 0.2), ("variant", [220, 330], 2.5), ("variant", [196, 294], 1.5),
             ("emu", [220, 277, 330], 1.0), ("variant", [440, 660], 1.0), ("control", [110, 165], 3.0)]
    for i, (kind, fr, sh) in enumerate(specs, 1):
        cid = f"c{i:02d}"
        write(d / "candidates" / f"{cid}.wav", tone(fr, sh))
        c = {"id": cid, "file": f"{cid}.wav", "kind": kind, "note": f"placeholder {fr} shape {sh}"}
        if i == 2:
            for name, f in (("bass", [110]), ("lead", [330])):
                write(d / "candidates" / f"{cid}_{name}.wav", tone(f, 1.0))
            c["stems"] = [{"name": "bass", "file": f"{cid}_bass.wav"}, {"name": "lead", "file": f"{cid}_lead.wav"}]
        cands.append(c)
    write(d / "candidates" / "v7.wav", tone([261, 392], 0.8))
    cands.append({"id": "v7", "file": "v7.wav", "kind": "control", "note": "V7 Pads", "reference_only": True})
    (d / "manifest.json").write_text(json.dumps({"window": {"start_sample": 647868, "sr": SR, "seconds": 4.897},
                                                  "reference": {"file": "original.wav"}, "candidates": cands}, indent=2))
    print("wrote", d)


if __name__ == "__main__":
    main()
