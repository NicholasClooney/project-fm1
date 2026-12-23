#!/usr/bin/env python3
"""Turn a review export from the music work into data for the track review page.

Usage:
  python3 build_data.py <wav_folder> <site_folder> --originals
  python3 build_data.py <export_folder> <site_folder> [--prefix t1]

The export folder holds <prefix>_notes.json plus the mp3 files it names
(original, one stem per part). This writes
  <site>/data/<track>/<version>/track.json   (compact notes, bars, part list)
  <site>/data/<track>/<version>/*.mp3        (copies of the audio)
and adds the track and version to <site>/data/tracks.json (newest version last).
Only what the page shows or plays is copied.
"""
import json, os, re, shutil, subprocess, sys, wave
from pathlib import Path

ORDER = ["melody1", "melody2", "strings", "keys", "bass", "drums"]   # top to bottom, score order
SHORT = {"melody1": "Mallet", "melody2": "Pan flute", "strings": "Strings",
         "keys": "Low key", "bass": "Bass", "drums": "Drums"}
GM_KIT = {35: "low kick", 36: "kick", 41: "low tom", 42: "closed hat", 44: "pedal hat",
          60: "high bongo", 61: "low bongo", 62: "muted conga", 63: "open conga",
          64: "low conga", 70: "shaker"}

def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")

def short_name(p):
    if p["id"] in SHORT:
        return SHORT[p["id"]]
    n = p["name"]
    if ": " in n:
        n = n.split(": ", 1)[1]
    n = n.split(" (")[0]
    return n[:1].upper() + n[1:]

def onset_seconds(path):
    """Time of the first sample louder than a tenth of the file's peak, in a correctly trimmed
    decode. The page measures the same thing after its own decode and shifts the audio by the
    difference, because some browsers keep an mp3's lead-in of about 25 ms."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-"],
                         capture_output=True, check=True).stdout
    a = np.abs(np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)).max(axis=1)
    sr = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                             "stream=sample_rate", "-of", "csv=p=0", path],
                            capture_output=True, text=True, check=True).stdout.strip())
    if a.max() <= 0:
        return None
    return round(float(np.argmax(a > 0.1 * a.max())) / sr, 6)

def build_originals(src, site):
    data = Path(site) / "data"
    catalog = data / "tracks.json"
    index = json.loads(catalog.read_text()) if catalog.exists() else {"tracks": []}
    for key in "t0 t1 f0 f1 d0 d1 d2 b0 b1 s1".split():
        source = Path(src) / f"sabgm_{key}.wav"
        with wave.open(str(source)) as wav:
            duration = wav.getnframes() / wav.getframerate()
        out = data / key / "original"
        out.mkdir(parents=True, exist_ok=True)
        audio = out / f"{key}_original.mp3"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", source, "-ar", "44100",
                        "-ac", "2", "-codec:a", "libmp3lame", "-q:a", "2", audio], check=True)
        entry = next((t for t in index["tracks"] if t["id"] == key), None)
        if entry is None:
            entry = {"id": key, "title": source.stem, "versions": []}
            index["tracks"].append(entry)
        versions = [v for v in entry["versions"] if v["id"] != "original"]
        grid = {}
        if versions:
            grid = json.loads((data / key / versions[-1]["id"] / "track.json").read_text())
        track = {"id": key, "title": entry["title"], "version": "Original",
                 "duration": duration, "sampleRate": 44100, "parts": [],
                 "bars": grid.get("bars", []), "beatsPerBar": grid.get("beatsPerBar"),
                 "bpm": grid.get("bpm"), "original": {"name": "Original recording",
                 "short": "Original", "audio": audio.name, "onset": onset_seconds(audio)}}
        (out / "track.json").write_text(json.dumps(track))
        entry["versions"] = [{"id": "original", "label": "Original"}, *versions]
        print(key, round(duration, 2))
    catalog.write_text(json.dumps(index, indent=1))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    src, site = args[0], args[1]
    if "--originals" in sys.argv:
        return build_originals(src, site)
    prefix = None
    if "--prefix" in sys.argv:
        prefix = sys.argv[sys.argv.index("--prefix") + 1]
    names = [f for f in os.listdir(src) if f.endswith("_notes.json") and (prefix is None or f.startswith(prefix + "_"))]
    if len(names) != 1:
        sys.exit("expected exactly one *_notes.json, found %r" % names)
    d = json.load(open(os.path.join(src, names[0])))
    track_title = d["track"]
    track_id = slug(track_title.replace("sabgm_", ""))
    version_label = d["version"]
    version_id = slug(version_label)
    out = os.path.join(site, "data", track_id, version_id)
    os.makedirs(out, exist_ok=True)

    def copy_audio(name):
        shutil.copyfile(os.path.join(src, name), os.path.join(out, name))
        return name

    bars = [round(float(x), 4) for x in d["bar_starts_seconds"]]
    duration = bars[-1] if bars[-1] > d["length_seconds"] - 0.5 else float(d["length_seconds"])
    parts = []
    src_parts = sorted(d["parts"], key=lambda p: ORDER.index(p["id"]) if p["id"] in ORDER else 99)
    for p in src_parts:
        notes = sorted(p["notes"], key=lambda n: (n["start"], n["pitch"]))
        part = {"id": p["id"], "name": p["name"], "short": short_name(p),
                "audio": copy_audio(p["audio"]) if p.get("audio") else None}
        if part["audio"]:
            part["onset"] = onset_seconds(os.path.join(out, part["audio"]))
        if p.get("approximate"):
            part["approximate"] = True
        if notes and "drum" in notes[0]:
            keys = []
            for n in notes:
                k = (n["drum"], n["pitch"])
                if k not in keys:
                    keys.append(k)
            # named drums first (in order of first hit), then kit pieces by pitch, high to low
            named = [k for k in keys if k[0] != "Percussion kit"]
            kit = sorted([k for k in keys if k[0] == "Percussion kit"], key=lambda k: -k[1])
            rows = named + kit
            part["kind"] = "rows"
            part["rows"] = [k[0] if k[0] != "Percussion kit" else "Kit: " + GM_KIT.get(k[1], "key %d" % k[1]) for k in rows]
            idx = {k: i for i, k in enumerate(rows)}
            part["notes"] = [[round(n["start"], 4), round(n["length"], 4), idx[(n["drum"], n["pitch"])], int(n["loudness"])] for n in notes]
        else:
            part["kind"] = "pitch"
            part["notes"] = [[round(n["start"], 4), round(n["length"], 4), int(n["pitch"]), int(n["loudness"])] for n in notes]
        parts.append(part)

    track = {"id": track_id, "title": track_title, "version": version_label,
             "duration": round(duration, 4), "sampleRate": d.get("sample_rate", 44100),
             "bpm": d.get("bpm"), "beatsPerBar": d.get("beats_per_bar", 4), "bars": bars,
             "original": {"name": "Original recording", "short": "Original", "audio": copy_audio(d["original"])},
             "parts": parts}
    track["original"]["onset"] = onset_seconds(os.path.join(out, track["original"]["audio"]))
    with open(os.path.join(out, "track.json"), "w") as f:
        json.dump(track, f, separators=(",", ":"))

    idx_path = os.path.join(site, "data", "tracks.json")
    index = json.load(open(idx_path)) if os.path.exists(idx_path) else {"tracks": []}
    t = next((t for t in index["tracks"] if t["id"] == track_id), None)
    if t is None:
        t = {"id": track_id, "title": track_title, "versions": []}
        index["tracks"].append(t)
    t["versions"] = [v for v in t["versions"] if v["id"] != version_id] + [{"id": version_id, "label": version_label}]
    with open(idx_path, "w") as f:
        json.dump(index, f, indent=1)
    files = sorted(os.listdir(out))
    print("wrote", out, files, "total %.1f MB" % (sum(os.path.getsize(os.path.join(out, x)) for x in files) / 1e6))

if __name__ == "__main__":
    main()
