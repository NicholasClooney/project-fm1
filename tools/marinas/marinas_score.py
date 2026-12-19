"""The Marinas arrangement from F (hand transcribed, 98 BPM) as score events.

Same notes as F's engine.bar(): bass/drum/knock/tone hits per bar, plus the flute line.
Drum/knock/tone 'pitch' is the fundamental of the hit, not a tuned note."""
from .events import Note, Score, hz_to_midi

LENGTH = 18.53
START = .695
BAR = 240 / 98
BPM = 98
LEAD = [(9.73, 80, .07), (9.8, 79, 1.2), (11, 77, .59), (11.59, 76, .61), (12.2, 77, 2.39),
        (14.61, 78, .06), (14.67, 77, 1.21), (15.89, 76, .6), (16.5, 74, .59), (17.1, 76, 1.43)]


def marinas_score(bars: int = 8, flute: bool = True) -> Score:
    notes = []
    def N(inst, f, t0, dur, vel, bright=0.0):
        notes.append(Note(inst, hz_to_midi(f), t0, dur, vel, True, bright))
    for j in range(bars):
        start = START + j * BAR
        at = lambda i: start + i * 15 / 98
        for i, f, v, d in [(3, 58.27, .26, .087), (7, 43.65, .25, .102), (9, 36.71, .167, .066), (11, 32.70, .21, .079), (15, 49, .25, .104)]:
            N("bass", f, at(i) + .001, d, v)
        if j == 0:
            N("bass", 49, at(0), .012, .135)
        for i, f, v, tail in [(1, 102, .258, .078), (2, 132, .056, .061), (4.65, 98, .12, .049), (5, 99, .107, .065),
                              (6.2, 107, .167, .063), (9, 103, .259, .059), (11.8, 106, .19, .09), (13, 103, .059, .05)]:
            N("drum", f, at(i), tail, v)
        for i, f, v, h in [(0, 515, .113, .064), (2, 620, .012, .012), (4, 346, .031, .021), (6, 515, .072, .059),
                           (8, 818, .045, .066), (10, 242, .011, .008), (12, 818, .038, .06), (14, 530, .016, .018)]:
            N("woodblock", f, at(i) + .022, .05, v, h)
        for i, f, v in [(1, 389, .043), (3, 223, .057), (5, 432, .052), (7, 588, .079), (9, 386, .044),
                        (11, 588, .083), (13, 526, .018), (15, 350, .052)]:
            N("woodblock", f, at(i) - .002, .05, v, .029 if i == 13 else .067)
        for i, f, v in [(3, 224, .089), (9.85, 242, .092), (12.2, 262, .051), (14.25, 366, .091)]:
            N("tone", f, at(i), .046, v)
    if flute:
        for u, n, d in LEAD:
            notes.append(Note("flute", float(n), u, d, 1.0))
    return Score(tuple(notes), LENGTH)
