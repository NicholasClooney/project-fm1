"""Write the t0 marker check as notes the Track review page can import.

    python3 -I tools/t0_agent_markers.py <page data>/t0/original/track.json <out folder>

<page data> is the data folder of a built Track review site that has the t0
original (experiments/stone-age-track-review, built with --originals). Its
track.json gives the title, version label, length and bar grid, so the bar and
beat written here are the ones the page shows.

Writes t0-agent-markers.json (the page's "Export all as JSON" shape, for its
import button) and t0-agent-markers.txt (the page's "Copy all" text). No audio.
"""
import json
import math
import sys
from pathlib import Path

PART, NOTE = "part", "note"
AGENT, SETTLED = "[agent] ", "[agent] [settled] "

# One row per line of the marker check in docs/research/t0-instrument-split.md:
# (seconds, kind, instrument, settled by the user's ear, text).
# kind "part" is the page's "New part" flag: an instrument starts here.
MARKERS = [
    (0.0, PART, "Deep drum, hand drums", False,
     "Marker 1 agrees: two parts from the first sample, a deep tuned drum that works as the bass "
     "line and a hand drum set."),
    (2.16, PART, "Triangle", False,
     "Marker 2 agrees: a triangle-like ping, first here (your click was 2.04), then on beat 4.5 of "
     "every bar."),
    (5.22, PART, "Shaker", False,
     "Marker 3: the shaker's first soft stroke is here, its first loud one at 5.84. Your click at "
     "5.73 was not late. Question: is this where you hear the shaker start?"),
    (7.67, NOTE, "Hand drums", False,
     "Marker 4: bar 4 is a fill. Extra slap strokes at 7.67, 7.96, 8.57 and 9.65 measure as the "
     "same slap drum, plus two extra deep-drum hits. No new instrument. Question: same hand drum "
     "playing a fill, or another drum?"),
    (9.79, PART, "Flute-like lead", False,
     "Marker 5: the flute-like lead starts here, after a drum pickup at 9.65 (your click was "
     "9.66). Question: is the lead what marker 5 means?"),
    (28.16, NOTE, "Flute-like lead", True,
     "The held C from here to 29.27 is the flute's last note, not a pad (your ear, 2026-12-23)."),
    (29.38, PART, "Struck mallet", True,
     "Marker 6 is the struck mallet entering, first note C6 (your ear, 2026-12-23; your click was "
     "29.18)."),
    (29.38, PART, "Plucked string", False,
     "Marker 7 agrees: the plucked string starts here together with the mallet (your click at "
     "29.61 is just before its second note at 29.69)."),
    (29.38, NOTE, "Shaker", True,
     "From here the shaker also plays on every beat. It is the same shaker, not a second high "
     "sound (your ear, 2026-12-23)."),
    (48.97, PART, "Vocal-like whoops", False,
     "Marker 8 agrees: vocal-like whoops, bars 21 to 28 only. Still open. Questions: what is it "
     "to your ear (a cuica, an animal call, a voice sample)? Is the rough FM sketch close enough "
     "to be worth building, or do we leave the vocal out?"),
    (48.97, NOTE, "Deep drum", True,
     "The measurement shows extra deep-drum hits from here to bar 27. You do not hear a change, "
     "so it is treated as no change: same drum, same part (your ear, 2026-12-23)."),
    (48.97, NOTE, "Shaker", False,
     "The first list had 'rattle bursts' from here. They measure as the same shaker's accents, "
     "3 dB louder. Question: do you hear anything new up high from bar 21?"),
    (61.22, NOTE, "Triangle", False,
     "The 'long triangle ring' of the first list, re-measured: a steady tone near 3.1 kHz through "
     "all of bar 26 (61.2 to 63.6), not starting at 63.66 as listed. The triangle's other two "
     "pitches do not ring long here, so it may not be the triangle. Still open. Question: do you "
     "hear a long high ring through this bar, and is it the triangle or part of the mallet's "
     "long note?"),
]


def fmt_time(t):
    """The page's fmtTime with two decimals: m:ss.ss."""
    t = math.floor(max(0.0, t) * 100 + 0.5) / 100
    m = int(t // 60)
    s = t - m * 60
    return f"{m}:{'0' if s < 10 else ''}{s:.2f}"


def bar_beat(track, t):
    """The page's barBeat: one-based bar and the beat cut (not rounded) to a tenth."""
    bars = track["bars"]
    if not bars:
        return None, None
    i = 0
    while i < len(bars) - 2 and bars[i + 1] <= t + 1e-6:
        i += 1
    share = min(0.99999, max(0.0, (t - bars[i]) / (bars[i + 1] - bars[i])))
    beat = 1 + share * track["beatsPerBar"]
    return i + 1, math.floor(beat * 10 + 1e-4) / 10


def notes(track):
    """The notes in the page's export shape, in the page's order (by time, then as listed)."""
    out = []
    for seconds, kind, instrument, settled, text in sorted(MARKERS, key=lambda m: m[0]):
        if not 0 <= seconds <= track["duration"]:
            raise ValueError(f"{seconds} s is outside the track")
        out.append({
            "seconds": seconds, "bar": bar_beat(track, seconds)[0], "kind": kind,
            "text": (SETTLED if settled else AGENT) + text,
            # The original has no part lanes, so the instrument rides in the lane label only.
            "part": None, "partName": instrument, "note": None,
            "done": settled, "version": track["version"],
        })
    return out


def copy_all_text(track, items):
    """The page's "Copy all" text for these notes."""
    lines = [f"Track review notes: {track['title']}, {track['version']}"]
    for i, n in enumerate(items):
        bar, beat = bar_beat(track, n["seconds"])
        where = f"bar {bar}, beat {beat:.1f}" if bar else "No bar grid"
        flag = "New part" if n["kind"] == PART else "Note"
        lines.append(f"{i + 1}) {fmt_time(n['seconds'])} ({where}) [{n['partName'] or 'Whole mix'}] "
                     f"[{flag}]: {n['text']}")
    return "\n".join(lines)


def main(track_json, out_dir):
    track = json.loads(Path(track_json).read_text())
    items = notes(track)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "t0-agent-markers.json").write_text(
        json.dumps({"track": track["id"], "notes": items}, indent=2, ensure_ascii=False) + "\n")
    (out / "t0-agent-markers.txt").write_text(copy_all_text(track, items) + "\n")
    return items


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    print(f"wrote {len(main(*sys.argv[1:]))} notes")
