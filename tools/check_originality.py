"""Flag generated MIDI that copies 4+ bars of melody or rhythm from a prompt or reference.

Usage (needs mido, e.g. the m22 venv):
  python tools/check_originality.py generated.mid reference.mid [reference2.mid ...] [--bpm 100] [--bars 4] [--from-bar N] [--from-bar N]

A bar window matches when its rhythm (sixteenth-step onsets) or its melodic
contour (top-note intervals, any transposition) is identical to a reference
window of the same length. Silent windows never match. Exit code 1 on a match.
"""
import argparse
import sys


def read_notes(path, bpm):
    """Return (start_beats, pitch) pairs sorted by start, timed in seconds at `bpm`."""
    import mido
    notes, now = [], 0.0
    for msg in mido.MidiFile(path):
        now += msg.time
        if msg.type == "note_on" and msg.velocity > 0 and msg.channel != 9:
            notes.append((now * bpm / 60, msg.note))
    return sorted(notes)


def bar_signatures(notes, beats_per_bar=4):
    """Per bar: (rhythm tuple of sixteenth steps, top-note pitch sequence)."""
    bars = {}
    for start, pitch in notes:
        bar, within = divmod(start, beats_per_bar)
        bars.setdefault(int(bar), []).append((round(within * 4), pitch))
    out = {}
    for bar, items in bars.items():
        steps = sorted({s for s, _ in items})
        top = [max(p for s, p in items if s == step) for step in steps]
        out[bar] = (tuple(steps), tuple(top))
    return out


def windows(notes, length, beats_per_bar=4):
    """Yield (first_bar, rhythm, contour) for every run of `length` non-empty bars."""
    sigs = bar_signatures(notes, beats_per_bar)
    for first in sorted(sigs):
        run = [sigs.get(first + i) for i in range(length)]
        if any(r is None for r in run):
            continue
        rhythm = tuple(r[0] for r in run)
        pitches = [p for r in run for p in r[1]]
        contour = tuple(b - a for a, b in zip(pitches, pitches[1:]))
        yield first, rhythm, contour


def matches(generated, reference, length=4):
    """Return [(generated_first_bar, kind)] for windows copied from reference."""
    rhythms, contours = set(), set()
    for _, rhythm, contour in windows(reference, length):
        rhythms.add(rhythm)
        if len(contour) >= 8:  # a contour of a few notes is too generic to count
            contours.add(contour)
    found = []
    for first, rhythm, contour in windows(generated, length):
        if sum(map(len, rhythm)) >= 4 and rhythm in rhythms:
            found.append((first, "rhythm"))
        if contour in contours:
            found.append((first, "melody"))
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generated")
    parser.add_argument("reference", nargs="+")
    parser.add_argument("--bars", type=int, default=4)
    parser.add_argument("--bpm", type=float, default=100, help="tempo of the music in all files")
    parser.add_argument("--from-bar", type=int, default=0, help="skip generated bars before this one (the prompt)")
    args = parser.parse_args()
    reference = sorted(n for path in args.reference for n in read_notes(path, args.bpm))
    found = matches([n for n in read_notes(args.generated, args.bpm) if n[0] >= 4 * args.from_bar], reference, args.bars)
    for first, kind in found:
        print(f"bars {first}-{first + args.bars - 1}: {kind} copied")
    print("too close" if found else "original")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
