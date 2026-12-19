"""Original game music for a single FM1 program."""
import json
from pathlib import Path
from typing import NamedTuple


class Scene(NamedTuple):
    tonic: int
    scale: tuple
    roots: tuple  # semitones above tonic
    lead: tuple
    bass_steps: tuple
    lead_steps: tuple
    velocity: int
    program: int
    cutoff: int
    decay: int
    mix: int


SCENES = {
    "town": Scene(38, (), (), (), (), (), 85, 0, 112, 19, 14),
    "battle": Scene(31, (), (), (), (), (), 91, 1, 32, 9, 6),
    "field": Scene(33, (0, 2, 3, 5, 7, 8, 10), (0, 5, 0, 3, 10, 3, 5, 7),
                   (57, 76), (0, 4), (0, 3, 4, 6), 62, 1, 65, 68, 38),
    "dungeon": Scene(36, (0, 2, 4, 7, 9), (0, 5, 0, 7),
                     (60, 72), (0,), (0, 3, 6), 54, 0, 26, 96, 65),
}


def track_phrase(name, track, rng):
    """Compose from unordered counts. Large jumps trade between two registers."""
    town = name == "town"
    stats = track["notes"]
    cells = [cell for cell, n in stats["common_bar_counts"].items() for _ in range(n)]
    rng.shuffle(cells)
    if town:
        # A quiet opening, a continuous middle and a short response.
        cells.sort(key=lambda c: c.count("x"))
        cells.append(cells.pop(2))
    scene = SCENES[name]
    tonic = scene.tonic
    roots = (0, 5, 0, 9, 5, 0, 5, 7) if town else (0, 3, 5, 8, 0, 8, 3, 5)
    degrees = stats["lead_degree_counts_from_tonic"]
    intervals = stats["lead_interval_counts_semitones"]
    low, middle, high = stats["lead_midi_p10_p50_p90"]
    candidates = [p for p in range(int(low)-2, int(high)+4)
                  if degrees[(p-tonic) % 12] >= 3]
    # Compensate for intervals with few possible landings inside the register.
    remaining = {int(k): v for k, v in intervals.items()}
    options = {d: sum(p + d in candidates for p in candidates) for d in remaining}
    previous = None
    for bar, cell in enumerate(cells):
        root = roots[bar % len(roots)]
        steps = [i for i, mark in enumerate(cell) if mark == "x"]
        if town:
            lead = steps if len(steps) >= 5 else steps[:2] if bar in (1, 4, 7, 23) else []
        else:
            # Alternate isolated calls with longer runs over a driving bass.
            count = (2, 1, 7, 6, 1, 0, 0, 1)[bar % 8]
            lead = steps[-count:] if count and bar % 2 == 0 else steps[:count]
        for i, step in enumerate(steps):
            t = bar * 8 + step
            accent = 9 if step in (0, 4) else 0
            if town:
                bass = 34 + (tonic + root + (7 if i % 2 else 0) - 34) % 12
                yield t, bass, 66 + accent, 0.68, 0
                if step not in lead:
                    yield t, 50 + (0, 2, 4, 2, 0, 4, 2, 0)[bar % 8], 55, 0.68, 2
            else:
                offset = rng.choice((0, 0, 3, 5)) if step in (3, 7) else 0
                bass = 29 + (tonic + root + offset - 29) % 12
                yield t, bass, scene.velocity + accent, 0.60, 0
            if step not in lead:
                continue
            restart = previous is None or t - last >= 3
            weights = []
            for p in candidates:
                degree = degrees[(p-tonic) % 12]
                if restart:
                    weight = degree / (1 + abs(p-middle))
                else:
                    delta = p - previous
                    count = remaining.get(delta, 0)
                    weight = max(0, count) * degree ** 0.25 / options[delta] if count else 0
                weights.append(weight)
            pitch = rng.choices(candidates, weights)[0] if any(weights) else previous
            if not restart:
                remaining[pitch - previous] -= 1
            previous = pitch
            last = t
            yield t, previous, (scene.velocity if town else 68) + accent, 0.68, 1


def phrase(name, profile, rng):
    if "track" in profile:
        yield from track_phrase(name, profile["track"], rng)
        return
    scene = SCENES[name]
    low, high = scene.lead
    pitches = [p for p in range(low, high + 1) if (p - scene.tonic) % 12 in scene.scale]
    # Two one-bar contours, repeated as A A' B A, then answered higher.
    def motif():
        line = [len(pitches) // 2]
        for _ in scene.lead_steps[1:]:
            step = rng.choice((-2, -1, 1, 2))
            line.append(max(0, min(len(pitches) - 1, line[-1] + step)))
        return line

    a, b = motif(), motif()
    # Quantize harmonic rhythm to half bars with a fixed turnaround.
    changes = max(1, min(16, round(32 * profile["chord_changes_per_min"] / profile["bpm"])))
    roots = [scene.roots[i % len(scene.roots)] for i in range(changes)]
    roots[-1] = scene.roots[-1]
    bass_gate = 3.5 if name == "field" else 7.6
    lead_gate = 0.8
    for bar, line in enumerate((a, a, b, a, a, a, b, a)):
        swell = (-16, 0, 23, 6)[bar % 4] if name == "field" else 0
        level = scene.velocity + swell
        accents = 3 if name == "dungeon" else 8
        for half in range(2):
            start = bar * 8 + half * 4
            root = scene.tonic + roots[start * changes // 64]
            for step in scene.bass_steps:
                if step // 4 != half:
                    continue
                bass = root
                if name == "dungeon":
                    bass = scene.tonic
                elif name == "field" and half:
                    bass = 33 + (root + 7 - 33) % 12
                yield bar * 8 + step, bass, level - (accents if step % 4 else 0), bass_gate, 0

            # Broken dyads sit between the bass and melody. Keep the registers disjoint.
            if name == "dungeon":
                intervals = (0 if half == 0 else 7,)
            else:
                intervals = (0, 7)
            for i, interval in enumerate(intervals):
                pitch = low - 12 + (root + interval - low) % 12
                yield start + 1 + 2 * i, pitch, level - accents, 1.6, 2

        steps = scene.lead_steps
        for i, (step, degree) in enumerate(zip(steps, line)):
            if bar % 4 == 1 and i == len(line) - 1:
                degree += 1
            degree += int(4 <= bar < 7)
            pitch = pitches[min(degree, len(pitches) - 1)]
            if bar == 7 and i == len(line) - 1:
                pitch = next(p for p in pitches if (p - scene.tonic) % 12 == 0)
            length = (steps + (8,))[i + 1] - step
            velocity = level + (accents if step % 4 == 0 else 0)
            yield bar * 8 + step, pitch, velocity, length * lead_gate, 1


def score(end, rng, name, split=False):
    """With split, notes go to channel 1 bass, 2 lead, 3 pad (for the Mac emulator)."""
    path = Path(__file__).parent / "profiles" / "stoneage.json"
    profile = json.loads(path.read_text())[name]
    scene = SCENES[name]
    fx = [(0, 1), (1, 0), (2, scene.cutoff), (4, 1), (5, 2),
          (6, scene.decay), (7, scene.mix), (8, 0)]
    events = [(0, (0xC0, scene.program))]
    events.extend((0, (0xB1, cc, value)) for cc, value in fx)
    eighth = 30000 / profile.get("track", profile)["bpm"]
    notes = list(phrase(name, profile, rng))
    offset = 0
    while 500 + offset * eighth < end:
        for step, pitch, velocity, gate, role in notes:
            channel = role if split else 0
            t = 500 + round((offset + step) * eighth)
            if t < end:
                events.append((t, (0x90 | channel, pitch, velocity)))
                events.append((min(end, t + round(gate * eighth)), (0x80 | channel, pitch, 0)))
        offset += 8 * (profile["track"]["notes"]["bar_count"] if "track" in profile else 8)
    return sorted(events, key=lambda event: event[0])
