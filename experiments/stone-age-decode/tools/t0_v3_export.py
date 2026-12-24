"""Write the t0 v3 listening files: wav plus m4a (AAC 256 kbps, macOS afconvert).

Usage, from experiments/stone-age-decode:

    scratch/venv/bin/python -I tools/t0_v3_export.py <lossless sabgm_t0.wav> <out dir>

Writes the full mix, each pitched part alone (with its echo), the drum layer
alone and an original-then-v3 comparison (four bars of the original, then the
same four bars of v3, from bars 1, 5, 13, 17, 21 and 25). Everything except the
pitched parts alone holds game audio: keep <out dir> out of Git.

    scratch/venv/bin/python -I tools/t0_v3_export.py review <lossless sabgm_t0.wav> <export dir>

writes the export folder that experiments/stone-age-track-review/tools/build_data.py
turns into the Track review page's local data (needs ffmpeg). Also local only.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import t0_v3 as T  # noqa: E402

COMPARE_FROM = (1, 5, 13, 17, 21, 25)


def fade(x, n=441):
    x = x.copy()
    x[:n] *= np.linspace(0, 1, n)[:, None]
    x[-n:] *= np.linspace(1, 0, n)[:, None]
    return x


def comparison(orig, mix):
    gap = np.zeros((int(0.35 * T.SR), 2))
    out = []
    for a in COMPARE_FROM:
        s, e = (a - 1) * T.BAR, (a + 3) * T.BAR
        out += [fade(orig[s:e]), gap, fade(mix[s:e]), gap]
    return np.concatenate(out)


def to_m4a(wav):
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "256000", str(wav), str(wav.with_suffix(".m4a"))], check=True)


def main(original_path, out_dir, convert=to_m4a):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    P = T.load_settings()
    mix, stems, drums, _, orig, _ = T.build(original_path, P)
    files = {"t0_v3_full_mix": mix, "t0_v3_drum_layer_alone": drums, "t0_original_then_v3": comparison(orig, mix)}
    for pid, _name in T.PARTS:
        if pid in stems:
            alone, _ = T.mixdown({pid: stems[pid]}, P, None)
            files[f"t0_v3_{pid}_alone"] = alone
    for name, x in files.items():
        wav = out / f"{name}.wav"
        sf.write(wav, x, T.SR, subtype="PCM_16")
        convert(wav)
    return sorted(files)

def to_mp3(wav):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-codec:a", "libmp3lame", "-q:a", "2",
                    str(wav.with_suffix(".mp3"))], check=True)
    wav.unlink()


def review_export(original_path, out_dir, convert=to_mp3):
    """Write the folder the Track review page's build_data.py reads: t0_notes.json plus one
    mp3 per row (original, drum layer, echo, each pitched part dry)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    P = T.load_settings()
    _mix, stems, drums, rv, orig, _ = T.build(original_path, P)
    audio = {"original": orig, "drums": drums, "reverb": rv}
    audio.update({pid: stems[pid][:T.N] for pid, _ in T.PARTS if pid in stems})
    for name, x in audio.items():
        wav = out / f"t0_{name}.wav"
        sf.write(wav, x, T.SR, subtype="PCM_16")
        convert(wav)
    parts = [dict(id="drums", name="Drums and percussion (cut from the original's bars 1 to 4 only)",
                  audio="t0_drums.mp3", approximate=True, notes=[]),
             dict(id="reverb", name="Echo of the pitched parts", audio="t0_reverb.mp3", notes=[])]
    parts += [dict(id=pid, name=name, audio=f"t0_{pid}.mp3", notes=T.note_rows(pid)) for pid, name in T.PARTS]
    doc = dict(track="sabgm_t0", version="v3", sample_rate=T.SR, length_seconds=round(T.N / T.SR, 3),
               bpm=round(T.BPM, 2), beats_per_bar=4,
               bar_starts_seconds=[round(i * T.BAR / T.SR, 4) for i in range(T.NB + 1)],
               original="t0_original.mp3", parts=parts)
    (out / "t0_notes.json").write_text(json.dumps(doc))
    return [p["id"] for p in parts]


if __name__ == "__main__":
    if len(sys.argv) == 3:
        print("wrote", main(sys.argv[1], sys.argv[2]))
    elif len(sys.argv) == 4 and sys.argv[1] == "review":
        print("wrote", review_export(sys.argv[2], sys.argv[3]))
    else:
        raise SystemExit(__doc__)
