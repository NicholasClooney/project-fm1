"""Build one FM1 voice per layer and scene from the M15 recipes (profiles/stoneage-instruments.json).

Run `python scene_voices.py` to rewrite voices/<scene>-<role>.vced (155-byte VCED).

Every voice is DX7 algorithm 5 (three 2-operator stacks). The main stack is
OP6 (modulator, with the recipe's feedback) into OP5 (carrier). A second stack,
OP2 into OP1, adds width: detuned for synth, bass and plucked families, a high
"tine" or "hammer" ratio for keys and piano. The recipe text sets the ratio,
the modulation index (modulator level) and the envelope; nothing is copied from
any recording, only these abstract numbers.
"""
import json
import re
from pathlib import Path

PROFILE = Path(__file__).with_name("profiles") / "stoneage-instruments.json"
DIR = Path(__file__).with_name("voices")
ALGORITHM = 4  # DX7 algorithm 5, zero based
SCENES = ("town", "battle", "dungeon")
LEAD_LABELS = ("synthesizer", "piano", "flute", "keyboard", "electricguitar", "guitar", "acousticguitar")
ACCOMPANIMENT_LABELS = ("piano", "keyboard", "acousticguitar", "guitar", "electricguitar", "synthesizer")
DRUM_LABELS = ("drums", "drummachine", "percussion")
ATTACK = {"instant": 99, "fast": 90, "slow": 55}
DECAY = {"short": 78, "medium": 62, "long": 46}
SUSTAIN = {"no": 0, "low": 25, "medium": 65, "high": 85, "full": 99}
INDEX = {"low": 52, "medium": 66, "high": 80}


def envelope(text):
    """Operator EG (R1..R4, L1..L4) from words like 'instant attack, short decay, low sustain'."""
    attack = next((v for k, v in ATTACK.items() if f"{k} attack" in text), 90)
    decay = next((v for k, v in DECAY.items() if f"{k} decay" in text), 62)
    sustain = next((v for k, v in SUSTAIN.items() if f"{k} sustain" in text), 65)
    if "decay to low sustain" in text:
        sustain = SUSTAIN["low"]
    release = 60 if sustain else 78
    return (attack, decay, 40 if sustain else 99, release), (99, sustain, sustain, 0)


def ratio(text):
    """(coarse, fine) for the modulator from a carrier:modulator ratio like '1:2.76'."""
    match = re.search(r"1:(\d+(?:\.\d+)?)", text)
    value = float(match.group(1)) if match else 1.0
    if value < 1:
        return 0, 0  # coarse 0 is 0.5
    coarse = min(31, int(value))
    return coarse, min(99, round((value / coarse - 1) * 100))


def operator(eg, level, coarse, fine=0, detune=7):
    rates, levels = eg
    return bytes((*rates, *levels, 50, 0, 0, 0, 0, 0, 0, 2, level, 0, coarse, fine, detune))


def build(recipe, name):
    """155 VCED bytes for one recipe dict from the instrument profile."""
    family = recipe["family"]
    rates, levels = envelope(recipe["envelope"])
    carrier_eg = (rates, levels)
    sustain = levels[1]
    index = next((v for k, v in INDEX.items() if recipe["mod_index"].startswith(k)), 66)
    coarse, fine = ratio(recipe["carrier_modulator_ratio"])
    tine = family in ("piano", "keys") or "1:14" in recipe["algorithm_idea"]
    # Modulator decays faster than the carrier so the attack is brighter than the sustain.
    mod_rates = (rates[0], min(99, rates[1] + 10), 40, rates[3])
    mod_levels = (99, max(0, sustain - 25), max(0, sustain - 25), 0)
    main_mod = operator((mod_rates, mod_levels), index, coarse, fine)
    main_car = operator(carrier_eg, 99, 1, 0, 7)
    second_ratio = (14, 0) if tine else (1, 0)
    second_mod = operator((mod_rates, mod_levels), 45 if tine else 40, *second_ratio, 7)
    second_car = operator(carrier_eg, 70 if "synth" in family or family == "bass" else 55,
                          1, 0, 9)  # detuned second carrier for width
    silent = operator(((99, 99, 99, 99), (0, 0, 0, 0)), 0, 1)
    ops = [second_car, second_mod, silent, silent, main_car, main_mod]  # OP1 .. OP6
    data = b"".join(reversed(ops))  # VCED lists OP6 first
    feedback = min(7, int(recipe.get("feedback_0_to_7", 0)))
    data += bytes((99, 99, 99, 99, 50, 50, 50, 50, ALGORITHM, feedback, 1, 35, 0, 0, 0, 0, 0, 0, 24))
    data += name.ljust(10)[:10].encode("ascii")
    assert len(data) == 155 and max(data) < 128, (len(data), max(data))
    return data


def pick_recipe(profile, scene, labels, skip=()):
    """Best recipe among labels for tracks of a scene kind: highest summed confidence."""
    score, best = {}, {}
    for track in profile["tracks"].values():
        if track["kind"] != scene:
            continue
        for item in track["instruments"]:
            label = item["label"]
            if label in labels and label not in skip:
                score[label] = score.get(label, 0) + item["confidence"]
                if label not in best or item["confidence"] > best[label][0]:
                    best[label] = (item["confidence"], item["recipe"])
    if not score:
        return None, None
    label = max(score, key=score.get)
    return label, best[label][1]


def scene_recipes(profile, scene):
    """Role -> (label, recipe) for lead, accompaniment, bass, percussion."""
    lead, lead_recipe = pick_recipe(profile, scene, LEAD_LABELS)
    acc, acc_recipe = pick_recipe(profile, scene, ACCOMPANIMENT_LABELS, skip=(lead,))
    bass, bass_recipe = pick_recipe(profile, scene, ("bass",))
    drum, drum_recipe = pick_recipe(profile, scene, DRUM_LABELS)
    roles = {"lead": (lead, lead_recipe), "accompaniment": (acc, acc_recipe),
             "bass": (bass, bass_recipe), "percussion": (drum, drum_recipe)}
    return {role: pair for role, pair in roles.items() if pair[1]}


def files(profile=None):
    """Map file stem '<scene>-<role>' to (label, 155 bytes)."""
    profile = profile or json.loads(PROFILE.read_text())
    out = {}
    for scene in SCENES:
        for role, (label, recipe) in scene_recipes(profile, scene).items():
            out[f"{scene}-{role}"] = (label, build(recipe, f"{scene[:3]} {role[:4]} {label[:2]}"))
    return out


def main():
    DIR.mkdir(exist_ok=True)
    for stem, (label, data) in files().items():
        (DIR / f"{stem}.vced").write_bytes(data)
        print(f"{stem}: {label}")


if __name__ == "__main__":
    main()
