#!/usr/bin/env python3
"""Audio to MIDI bake-off and batch transcription for the StoneAge scenes.

Subcommands (run from experiments/stone-age-fm, inside a venv with demucs, basic-pitch,
transkun, pretty_midi, librosa, mir_eval, soundfile and numpy<2):

  stems  WAV OUTDIR           Demucs htdemucs stems (bass, drums, other, vocals)
  bp     WAV OUT.mid          Basic Pitch on one file, one MIDI track
  bpstems STEMDIR OUT.mid     Basic Pitch per stem, one MIDI track per stem
  transkun WAV OUT.mid        transkun (piano model) on one file
  eval   WAV MID [STEMDIR]    score a MIDI against its audio (prints JSON)
  batch  WAVDIR STEMROOT OUTROOT   best recipe on every scene (see BEST)

Only abstract rules and results go in Git. Audio and MIDI stay in scratch/.
"""
import json
import os
import subprocess
import sys

import numpy as np

SR = 22050
HOP = 512


def load_mono(path, sr=SR):
    import librosa
    y, _ = librosa.load(path, sr=sr, mono=True)
    return y


# Per-stem Basic Pitch settings: (min Hz, max Hz, onset thr, frame thr, min note ms)
STEM_PARAMS = {
    "bass": (30, 330, 0.5, 0.3, 80),
    "other": (80, 3000, 0.5, 0.3, 80),
    "vocals": (120, 3000, 0.6, 0.35, 100),
}


def _bp_model():
    from basic_pitch import FilenameSuffix, build_icassp_2022_model_path
    from basic_pitch.inference import Model
    return Model(build_icassp_2022_model_path(FilenameSuffix.onnx))


def bp_notes(wav, model, fmin=None, fmax=None, onset=0.5, frame=0.3, minms=127):
    """Return list of (start, end, pitch, velocity) from Basic Pitch."""
    from basic_pitch.inference import predict
    _, _, ev = predict(
        wav, model_or_model_path=model, onset_threshold=onset,
        frame_threshold=frame, minimum_note_length=minms,
        minimum_frequency=fmin, maximum_frequency=fmax,
        melodia_trick=True, multiple_pitch_bends=False)
    return [(float(s), float(e), int(p), int(min(127, max(20, a * 127))))
            for s, e, p, a, _ in ev]


def write_midi(tracks, out, tempo=120.0):
    """tracks: {name: (program, is_drum, notes)} to one multi-track MIDI."""
    import pretty_midi
    pm = pretty_midi.PrettyMIDI(initial_tempo=tempo)
    for name, (prog, drum, notes) in tracks.items():
        inst = pretty_midi.Instrument(program=prog, is_drum=drum, name=name)
        for s, e, p, v in notes:
            if e > s:
                inst.notes.append(pretty_midi.Note(v, p, s, e))
        pm.instruments.append(inst)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    pm.write(out)
    return pm


def cmd_stems(wav, outdir):
    subprocess.run([sys.executable, "-m", "demucs", "-n", "htdemucs", "-d", "mps",
                    "-o", outdir, wav], check=True)


def cmd_bp(wav, out):
    notes = bp_notes(wav, _bp_model())
    write_midi({"mix": (0, False, notes)}, out)


def drum_onsets(wav, thr_delta=0.2):
    """Crude drum track from the drums stem: low = kick (36), high = snare/hat."""
    import librosa
    y = load_mono(wav)
    out = []
    for lo, hi, pitch in ((30, 150, 36), (150, 2500, 38), (5000, 11000, 42)):
        from scipy.signal import butter, sosfilt
        sos = butter(4, [lo, hi], btype="band", fs=SR, output="sos")
        f = sosfilt(sos, y)
        env = librosa.onset.onset_strength(y=f, sr=SR, hop_length=HOP)
        on = librosa.onset.onset_detect(onset_envelope=env, sr=SR, hop_length=HOP,
                                        delta=thr_delta, units="time")
        out += [(float(t), float(t) + 0.08, pitch, 100) for t in on]
    return sorted(out)


def cmd_bpstems(stemdir, out):
    model = _bp_model()
    tracks = {}
    progs = {"bass": 38, "other": 80, "vocals": 81}
    for name, (fmin, fmax, on, fr, ms) in STEM_PARAMS.items():
        path = os.path.join(stemdir, name + ".wav")
        if os.path.exists(path):
            tracks[name] = (progs[name], False,
                            bp_notes(path, model, fmin, fmax, on, fr, ms))
    dpath = os.path.join(stemdir, "drums.wav")
    if os.path.exists(dpath):
        tracks["drums"] = (0, True, drum_onsets(dpath))
    write_midi(tracks, out)


def cmd_transkun(wav, out):
    # torch 2.16 dropped torch.jit.script, which transkun uses as a decorator
    code = ("import sys, torch; torch.jit.script = lambda f, *a, **k: f; "
            "from transkun.transcribe import main; sys.argv = ['transkun'] + sys.argv[1:]; main()")
    subprocess.run([sys.executable, "-c", code, wav, out, "--device", "cpu"], check=True)


# ---------------------------------------------------------------- evaluation

def render(pm, sr=SR):
    """Additive render (sine plus two harmonics per note, drums skipped)."""
    import pretty_midi
    n = int((pm.get_end_time() + 1) * sr)
    y = np.zeros(n)
    for inst in pm.instruments:
        if inst.is_drum:
            continue  # clicks would only add broadband noise to the chroma
        for nt in inst.notes:
            i0, i1 = int(nt.start * sr), min(n, int(nt.end * sr))
            if i1 <= i0:
                continue
            t = np.arange(i1 - i0) / sr
            f = pretty_midi.note_number_to_hz(nt.pitch)
            w = np.sin(2 * np.pi * f * t) + 0.4 * np.sin(4 * np.pi * f * t) \
                + 0.2 * np.sin(6 * np.pi * f * t)
            env = np.minimum(1, t / 0.01) * np.exp(-t * 1.5)
            y[i0:i1] += w * env * nt.velocity / 127 * 0.1
    return y / max(1e-9, np.abs(y).max())


def chroma(y, sr=SR):
    import librosa
    return librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=HOP)


def corr_frames(a, b):
    m = min(a.shape[1], b.shape[1])
    a, b = a[:, :m], b[:, :m]
    num = (a * b).sum(0)
    den = np.linalg.norm(a, axis=0) * np.linalg.norm(b, axis=0) + 1e-9
    keep = np.linalg.norm(a, axis=0) > 0.3
    return float(np.mean(num[keep] / den[keep])) if keep.any() else 0.0


def onset_f1(pm, wav_y, tol=0.05):
    import librosa
    import mir_eval
    env = librosa.onset.onset_strength(y=wav_y, sr=SR, hop_length=HOP)
    ref = librosa.onset.onset_detect(onset_envelope=env, sr=SR, hop_length=HOP,
                                     units="time", backtrack=False)
    est = np.array(sorted({round(n.start, 3) for i in pm.instruments
                           for n in i.notes}))
    if len(ref) == 0 or len(est) == 0:
        return 0.0, 0.0, 0.0
    f, p, r = mir_eval.onset.f_measure(ref, est, window=tol)
    return p, r, f


def stem_coverage(pm, stemdir):
    """Per stem: share of loud stem frames with a MIDI note active in the track
    that maps to it, and share of active note frames over a quiet stem."""
    import librosa
    maps = {"bass": "bass", "other": "other", "vocals": "vocals", "drums": "drums"}
    res = {}
    for stem in maps:
        path = os.path.join(stemdir, stem + ".wav")
        if not os.path.exists(path):
            continue
        y = load_mono(path)
        rms = librosa.feature.rms(y=y, hop_length=HOP)[0]
        loud = rms > 0.2 * rms.max() if rms.max() > 1e-4 else rms > 1
        inst = [i for i in pm.instruments if i.name == stem]
        act = np.zeros(len(rms), bool)
        for i in inst:
            for n in i.notes:
                a = int(n.start * SR / HOP)
                b = int((n.end if not i.is_drum else n.start + 0.1) * SR / HOP) + 1
                act[a:b] = True
        res[stem] = {
            "stem_share": round(float(rms.max()), 3),
            "covered": round(float((act & loud).sum() / max(1, loud.sum())), 3),
            "spurious": round(float((act & ~loud).sum() / max(1, act.sum())), 3)
            if act.any() else None,
        }
    return res


def cmd_eval(wav, mid, stemdir=None):
    import pretty_midi
    pm = pretty_midi.PrettyMIDI(mid)
    y = load_mono(wav)
    r = render(pm)
    ca, cr = chroma(y), chroma(r)
    # best-offset chroma, in case a model shifts timing
    p, rc, f = onset_f1(pm, y)
    notes = [n for i in pm.instruments if not i.is_drum for n in i.notes]
    out = {
        "notes": len(notes),
        "tracks": {i.name: len(i.notes) for i in pm.instruments},
        "chroma_corr": round(corr_frames(ca, cr), 3),
        "onset_f1_50ms": round(float(f), 3),
        "onset_prec": round(float(p), 3),
        "onset_rec": round(float(rc), 3),
        "pitch_range": [min(n.pitch for n in notes), max(n.pitch for n in notes)]
        if notes else None,
        "notes_per_sec": round(len(notes) / max(1, pm.get_end_time()), 2),
    }
    if stemdir:
        out["stems"] = stem_coverage(pm, stemdir)
    return out


BEST = "bpstems"


def cmd_batch(wavdir, stemroot, outroot):
    names = sorted(f[:-4] for f in os.listdir(wavdir) if f.endswith(".wav"))
    for n in names:
        sd = os.path.join(stemroot, n)
        out = os.path.join(outroot, n, n + ".mid")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        cmd_bpstems(sd, out)
        res = cmd_eval(os.path.join(wavdir, n + ".wav"), out, sd)
        with open(os.path.join(outroot, n, "eval.json"), "w") as fh:
            json.dump(res, fh, indent=1)
        print(n, res["notes"], res["chroma_corr"], res["onset_f1_50ms"], flush=True)


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    c, a = argv[1], argv[2:]
    fn = {"stems": cmd_stems, "bp": cmd_bp, "bpstems": cmd_bpstems,
          "transkun": cmd_transkun, "batch": cmd_batch}.get(c)
    if c == "eval":
        print(json.dumps(cmd_eval(*a), indent=1))
    elif fn:
        fn(*a)
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
