"""Original eight-bar game music for a single FM1 program."""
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
    "town": Scene(35, (0, 2, 4, 5, 7, 9, 11), (0, 5, 7, 9, 2, 7, 5, 7),
                  (64, 81), (0, 2, 4, 6), (0, 2, 3, 4, 6), 78, 0, 102, 28, 18),
    "field": Scene(33, (0, 2, 3, 5, 7, 8, 10), (0, 5, 0, 3, 10, 3, 5, 7),
                   (57, 76), (0, 4), (0, 3, 4, 6), 62, 1, 65, 68, 38),
    "battle": Scene(31, (0, 3, 5, 7, 10), (0, 3, 5, 7, 5, 3),
                    (52, 69), (0, 2, 4, 6), (0, 1, 3, 4, 6), 91, 1, 41, 14, 10),
    "dungeon": Scene(36, (0, 2, 4, 7, 9), (0, 5, 0, 7),
                     (60, 72), (0,), (0, 3, 6), 54, 0, 26, 96, 65),
}


def phrase(name, profile, rng):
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
    bass_gate = {"town": 1.3, "field": 3.5, "battle": 0.8, "dungeon": 7.6}[name]
    lead_gate = 0.55 if name == "battle" else 0.8
    for bar, line in enumerate((a, a, b, a, a, a, b, a)):
        swell = (-16, 0, 23, 6)[bar % 4] if name == "field" else 0
        level = scene.velocity + swell
        accents = 3 if name in ("battle", "dungeon") else 8
        for half in range(2):
            start = bar * 8 + half * 4
            root = scene.tonic + roots[start * changes // 64]
            for step in scene.bass_steps:
                if step // 4 != half:
                    continue
                bass = root
                if name == "dungeon":
                    bass = scene.tonic
                elif name == "town" and step % 4:
                    bass = 34 + (root + 7 - 34) % 12
                elif name == "field" and half:
                    bass = 33 + (root + 7 - 33) % 12
                yield bar * 8 + step, bass, level - (accents if step % 4 else 0), bass_gate

            # Broken dyads sit between the bass and melody. Keep the registers disjoint.
            if name == "town":
                intervals = (5, 4 if (root + 4 - scene.tonic) % 12 in scene.scale else 3)
            elif name == "dungeon":
                intervals = (0 if half == 0 else 7,)
            else:
                intervals = (0, 7)
            for i, interval in enumerate(intervals):
                pitch = low - 12 + (root + interval - low) % 12
                yield start + 1 + 2 * i, pitch, level - accents, 0.7 if name == "battle" else 1.6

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
            yield bar * 8 + step, pitch, velocity, length * lead_gate


def score(end, rng, name):
    path = Path(__file__).parent / "profiles" / "stoneage.json"
    profile = json.loads(path.read_text())[name]
    scene = SCENES[name]
    fx = [(0, 1), (1, 0), (2, scene.cutoff), (4, 1), (5, 2),
          (6, scene.decay), (7, scene.mix), (8, 0)]
    events = [(0, (0xC0, scene.program))]
    events.extend((0, (0xB1, cc, value)) for cc, value in fx)
    eighth = 30000 / profile["bpm"]
    notes = list(phrase(name, profile, rng))
    offset = 0
    while 500 + offset * eighth < end:
        for step, pitch, velocity, gate in notes:
            t = 500 + round((offset + step) * eighth)
            if t < end:
                events.append((t, (0x90, pitch, velocity)))
                events.append((min(end, t + round(gate * eighth)), (0x80, pitch, 0)))
        offset += 64
    return sorted(events, key=lambda event: event[0])
