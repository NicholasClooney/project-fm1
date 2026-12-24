"""t0 v3 notes, written by hand from measurements on the lossless original.

bar and beat are 1-based, len is in beats, lvl is dB re the track's RMS (level
of the note's strongest partial). See docs/research/t0-v3.md for how each part
was measured.
"""
NAME = {"C": 0, "C#": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "Ab": 8, "A": 9, "Bb": 10, "B": 11}


def m(s):
    return NAME[s[:-1]] + 12 * (int(s[-1]) + 1)


def lead_notes():
    """Bars 5 to 12. v2's 16 notes, plus the held C5 that ends the line."""
    out = []

    def ph(bar, seq, first_fall=None):
        prev = None
        for b0, b1, name, lvl in seq:
            n = dict(part="lead", bar=bar, beat=b0, len=b1 - b0, midi=m(name), lvl=lvl)
            if prev is not None:
                n["from"] = prev
            elif first_fall:
                n["fall"] = first_fall
            out.append(n)
            prev = m(name)

    for a in (5, 9):
        ph(a, [(1.04, 3.19, "G5", 0.0), (3.19, 4.14, "F5", 1.2), (4.14, 5.10, "E5", 1.3)], first_fall=0.07)
        ph(a + 1, [(1.11, 5.05, "F5", -0.4)])
        ph(a + 2, [(1.13, 3.19, "F5", 2.0), (3.19, 4.10, "E5", 1.2), (4.10, 5.10, "D5", -4.5)])
        if a == 5:
            ph(a + 3, [(1.13, 5.05, "E5", -0.3)])
        else:
            ph(a + 3, [(1.07, 3.00, "E5", 0.0), (3.00, 4.82, "C5", -11.0)])
    return out


def mallet_notes():
    """Bars 13 to 20 and 25 to 26: one melody line, each note rings until the next."""
    out = []

    def line(bar, seq, **extra):
        for beat, name, ln, lvl in seq:
            out.append(dict(part="mallet", bar=bar, beat=beat, len=ln, midi=m(name), lvl=lvl, **extra))

    line(13, [(1.0, "C6", 2.0, 0.0), (3.0, "Bb5", 0.5, 0.0), (3.5, "G5", 0.5, -1.0),
              (4.0, "F5", 0.5, -4.0), (4.5, "E5", 0.5, -1.0)])
    line(14, [(1.0, "C5", 1.6, -3.0)])
    line(15, [(1.0, "E5", 2.0, -2.0), (3.0, "F5", 0.5, -2.0), (3.5, "D5", 0.5, -5.0), (4.0, "Bb4", 1.0, -3.0)])
    line(16, [(1.0, "C5", 1.6, -8.0)])
    line(17, [(1.0, "C6", 2.0, -1.0), (3.0, "Bb5", 0.5, 0.0), (3.5, "G5", 0.5, 0.0),
              (4.0, "F5", 0.5, 1.0), (4.5, "G5", 0.5, -4.0)])
    line(18, [(1.0, "E5", 1.6, -6.0)])
    line(19, [(1.0, "C5", 2.0, -3.0), (3.0, "Bb4", 0.5, -6.0), (3.5, "D5", 0.5, 3.0),
              (4.0, "F5", 0.5, 0.0), (4.5, "Bb4", 0.5, -4.0)])
    line(20, [(1.0, "C5", 1.6, -10.0)])
    # bars 25 and 26: the first and the last note do not fade, they are held
    line(25, [(1.0, "Eb6", 2.0, -5.0)], fade=2.0, pulse=12.7)
    line(25, [(3.0, "C6", 0.33, -7.0), (3.33, "Bb5", 0.92, -6.0), (4.25, "F5", 0.37, -8.0), (4.62, "E5", 0.38, -8.0)])
    line(26, [(1.0, "C5", 4.3, -13.0)], fade=2.0, pulse=3.3, h6=-8.0)
    return out


def pluck_notes():
    """Bars 13 to 20: straight eighth notes, a two-bar pattern played four times."""
    odd = ["Bb3", "C4", "F4", "E4", "C4", "Bb3", "F3", "Ab3"]
    even = ["Bb3", "C4", "F4", "E4", "C4", "F4", "G5", "Bb3"]
    out = []
    for bar in range(13, 21):
        for k, name in enumerate(odd if bar % 2 else even):
            out.append(dict(part="pluck", bar=bar, beat=1 + 0.5 * k, len=1.0, midi=m(name), lvl=-14.0 if name == "G5" else -18.0))
    return out


# Deep drum strokes: (beat, nearest note, measured Hz, level, 2nd overtone dB or None, fade dB/s, length, bend in cents)
DEEP_BAR = [
    (1.00, "B1", 62.5, 6.0, -14.0, 55, 0.9, 0),
    (1.30, "Ab2", 107.0, 1.0, None, 45, 0.6, -80),
    (2.00, "G1", 49.5, 3.0, 4.0, 45, 0.7, 0),
    (2.50, "Ab2", 101.0, 5.0, None, 60, 0.48, 450),
    (3.00, "Bb1", 58.8, 2.0, 4.0, 45, 0.5, 0),
    (3.30, "Bb2", 117.0, -2.0, None, 45, 0.2, 0),
    (3.52, "G2", 98.0, 0.0, None, 35, 0.28, 0),
    (3.80, "A2", 112.0, 2.0, None, 50, 0.25, -150),
    (4.00, "F1", 44.5, 3.0, 3.0, 40, 0.5, 0),
    (4.50, "D2", 74.5, 6.0, None, 65, 0.5, -80),
    (4.50, "Ab2", 101.0, 3.0, None, 60, 0.48, 450),
]
# Extra strokes of the fill bars (4, 12 and 20) and of bar 28.
DEEP_FILL = [
    (1.50, "B1", 62.7, 3.0, None, 50, 0.9, 0),
    (2.80, "B1", 64.0, -3.0, None, 50, 0.2, 0),
    (3.00, "B1", 61.2, 4.0, None, 45, 0.45, 0),
    (3.50, "B1", 63.9, -4.0, None, 50, 0.25, 0),
    (4.00, "B1", 62.1, 0.0, None, 50, 0.4, 0),
    (4.80, "C#2", 68.5, 3.0, None, 60, 0.2, 0),
]
DEEP_FILL_28 = [
    (1.00, "Ab2", 106.0, 1.0, None, 45, 0.9, 0),
    (1.50, "B1", 62.7, 1.0, None, 50, 0.9, 0),
    (1.80, "A2", 108.5, 1.0, None, 50, 0.2, 0),
    (3.30, "A2", 112.0, 1.0, None, 50, 0.2, 0),
    (4.00, "B1", 62.9, 5.0, None, 50, 0.4, 0),
    (4.00, "G2", 99.8, 4.0, None, 50, 0.4, 0),
    (4.80, "C#2", 68.6, 4.0, None, 60, 0.2, 0),
]


def deep_notes():
    """All 29 bars: one bar pattern, with extra strokes in bars 4, 12, 20 and 28.

    The original adds strokes in bars 21 to 27 as well (measured); the user
    hears no change there, so they are left out.
    """
    out = []
    for bar in range(1, 30):
        rows = list(DEEP_BAR)
        if bar in (4, 12, 20):
            rows += DEEP_FILL
        elif bar == 28:
            rows += DEEP_FILL_28
        for beat, name, f, lvl, h2, fade, ln, rise in rows:
            n = dict(part="deep", bar=bar, beat=beat, len=ln, midi=m(name), hz=f, lvl=lvl, fade=fade)
            if h2 is not None:
                n["h2"] = h2
            if rise:
                n["rise"] = rise
            out.append(n)
    return out


def all_notes():
    return lead_notes() + mallet_notes() + pluck_notes() + deep_notes()
