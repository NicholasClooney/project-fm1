"""Map an instrument label plus measured timbre to an FM1 (6-operator, DX7-style) voice recipe hint.

Hints, not patches: they name an algorithm idea, carrier:modulator ratios, a rough
modulation index, an envelope shape and the feedback level (FM1 feedback is 0 to 7).
"""

# label: (family, algorithm idea, c:m ratio, mod index, attack/decay/sustain note, feedback)
BASE = {
    "synthesizer": ("synth lead", "2-op stack (one modulator into one carrier), add a detuned second stack for width", "1:1", "medium", "fast attack, high sustain", 2),
    "sampler": ("synth", "2-op stack", "1:1", "medium", "fast attack, medium decay", 2),
    "keyboard": ("keys", "2-op stack plus a high 1:14 'tine' modulator", "1:1", "low to medium", "instant attack, decay to low sustain", 2),
    "piano": ("piano", "two 2-op stacks: body 1:1, hammer 1:14 with very fast decay", "1:1 and 1:14", "medium, drops with time", "instant attack, long decay, low sustain", 1),
    "electricpiano": ("electric piano", "2-op stack, bell-like 1:14 tine on top (DX7 E.Piano style)", "1:1 and 1:14", "low to medium", "instant attack, medium decay, low sustain", 3),
    "rhodes": ("electric piano", "2-op stack, 1:14 tine", "1:1 and 1:14", "low to medium", "instant attack, medium decay", 3),
    "bass": ("bass", "single 2-op stack, modulator ratio 1:1 or 1:2", "1:1", "medium, decays fast", "instant attack, short decay, medium sustain", 4),
    "acousticbassguitar": ("plucked bass", "2-op stack, fast-decaying modulator", "1:1", "medium", "instant attack, short decay, low sustain", 3),
    "doublebass": ("plucked bass", "2-op stack, fast-decaying modulator", "1:1", "medium", "instant attack, medium decay", 3),
    "electricguitar": ("plucked string, bright", "2-op stack plus a feedback operator for edge", "1:1", "medium to high", "instant attack, medium decay, medium sustain", 5),
    "guitar": ("plucked string", "2-op stack, modulator decays quicker than the carrier", "1:1", "medium", "instant attack, medium decay, low sustain", 3),
    "acousticguitar": ("plucked string", "2-op stack, modulator decays quicker than the carrier", "1:1", "low to medium", "instant attack, medium decay, low sustain", 3),
    "classicalguitar": ("plucked string", "2-op stack, soft pluck", "1:1", "low", "instant attack, medium decay, low sustain", 2),
    "harp": ("plucked string", "2-op stack, very short modulator decay", "1:1", "low", "instant attack, long decay, no sustain", 1),
    "flute": ("flute / pan flute", "2-op stack, breath noise via feedback on the modulator", "1:1", "low", "slow attack (60 to 150 ms), full sustain", 5),
    "clarinet": ("reed, odd harmonics", "2-op stack, modulator ratio 2 for odd harmonics", "1:2", "low to medium", "medium attack, full sustain", 3),
    "oboe": ("reed", "2-op stack, brighter modulator", "1:1", "medium", "medium attack, full sustain", 3),
    "saxophone": ("reed", "2-op stack with feedback", "1:1", "medium", "medium attack, full sustain", 4),
    "harmonica": ("reed", "2-op stack, feedback for buzz", "1:1", "medium", "medium attack, full sustain", 4),
    "accordion": ("reed organ", "two detuned 2-op stacks (musette)", "1:1", "low to medium", "medium attack, full sustain", 2),
    "brass": ("brass", "2-op stack whose index swells with the envelope", "1:1", "medium, rises on attack", "slow attack (60 to 120 ms), high sustain", 3),
    "trumpet": ("brass", "2-op stack, index swells with the envelope", "1:1", "medium to high", "medium attack, high sustain", 3),
    "trombone": ("brass", "2-op stack, index swells with the envelope", "1:1", "medium", "slow attack, high sustain", 3),
    "horn": ("brass, soft", "2-op stack, gentle index swell", "1:1", "low to medium", "slow attack, high sustain", 2),
    "strings": ("string ensemble", "two detuned 2-op stacks (saw-like), slow attack", "1:1 and 1:1 detuned", "medium", "slow attack (200 ms or more), full sustain, long release", 4),
    "violin": ("bowed string", "2-op stack with feedback for saw edge, vibrato", "1:1", "medium", "medium attack, full sustain", 4),
    "viola": ("bowed string", "2-op stack with feedback, vibrato", "1:1", "medium", "medium attack, full sustain", 4),
    "cello": ("bowed string", "2-op stack with feedback, vibrato", "1:1", "medium", "medium attack, full sustain", 4),
    "orchestra": ("string ensemble", "two detuned 2-op stacks, slow attack", "1:1", "medium", "slow attack, long release", 3),
    "pad": ("pad", "two detuned 1:1 stacks, low index, slow LFO on index", "1:1", "low", "very slow attack (400 ms or more), long release", 2),
    "organ": ("organ", "additive-like: carriers at 1:1, 2:1, 3:1 with no modulation", "1:1, 2:1, 3:1", "very low", "instant attack, full sustain", 0),
    "pipeorgan": ("organ", "additive-like: carriers at 1:1, 2:1, 4:1, light feedback", "1:1, 2:1, 4:1", "very low", "slow attack, full sustain", 1),
    "bell": ("bell", "2-op stack, inharmonic modulator", "1:3.5 (or 1:1.41)", "high, decays", "instant attack, very long decay, no sustain", 0),
    "voice": ("choir / vocal pad", "two stacks, formant-like fixed modulators, vibrato", "1:1 and 1:2", "low", "slow attack, full sustain", 2),
    "drums": ("drum", "noise-like: high feedback on a low carrier, pitch envelope on the carrier", "1:0.5, inharmonic", "high", "instant attack, short decay, no sustain", 7),
    "drummachine": ("drum", "noise-like: high feedback, pitch envelope", "1:0.5, inharmonic", "high", "instant attack, short decay, no sustain", 7),
    "percussion": ("percussion", "inharmonic 2-op stack, short decay", "1:2.76", "medium to high", "instant attack, short decay, no sustain", 4),
    "bongo": ("hand drum", "low carrier with a pitch drop, small noise", "1:1.5", "medium", "instant attack, very short decay", 3),
    "beat": ("drum", "noise-like: high feedback, pitch envelope", "inharmonic", "high", "instant attack, short decay", 7),
    "computer": ("chip synth", "single carrier, high feedback for square-like wave", "1:1", "low", "instant attack, full sustain", 6),
}
FALLBACK = ("generic", "2-op stack", "1:1", "medium", "fast attack, medium sustain", 2)
PERCUSSIVE = {"drums", "drummachine", "percussion", "bongo", "beat"}


def recipe(label, stem, env, timbre):
    """Return a recipe dict for one label, tuned by the measured stem numbers."""
    family, algo, ratio, index, shape, feedback = BASE.get(label, FALLBACK)
    notes = []
    attack = env.get("attack_s")
    if attack is not None and label not in PERCUSSIVE:
        if attack >= 0.15:
            notes.append(f"measured attack {attack:.2f} s: slow attack")
        elif attack <= 0.07:
            notes.append(f"measured attack {attack:.2f} s: instant attack (analysis hop limits this to about 0.06 s)")
    sustain = env.get("sustain")
    if sustain is not None:
        notes.append("held notes (sustain " + f"{sustain:.2f} of peak)" if sustain >= 0.6 else
                     f"decaying notes (sustain {sustain:.2f} of peak)")
    odd = timbre.get("odd_even_ratio")
    if odd is not None and odd >= 1.5 and label not in PERCUSSIVE:
        ratio = "1:2 (odd harmonics dominate, measured)"
    inh = timbre.get("inharmonicity")
    if inh is not None and inh >= 0.03 and label not in PERCUSSIVE | {"bell"}:
        notes.append(f"partials off the harmonic series ({inh:.3f}): try modulator ratio 1:1.41")
    bright = timbre.get("brightness_centroid_over_f0")
    if bright is not None:
        index = f"{index}; centroid is {bright:.1f}x f0, so " + (
            "keep index low (0.5 to 1)" if bright < 3 else "index about 1 to 2.5" if bright < 8 else "index 3 or higher, or add a high 1:14 modulator")
    flat = timbre.get("noisiness_flatness")
    if flat is not None and flat >= 0.01 and label not in PERCUSSIVE:
        feedback = max(feedback, 5)
        notes.append("noisy spectrum: raise feedback for breath or buzz")
    if timbre.get("vibrato_rate_hz"):
        notes.append(f"vibrato about {timbre['vibrato_rate_hz']} Hz, {timbre['vibrato_depth_cents']} cents: pitch LFO")
    if timbre.get("register_midi_median"):
        notes.append(f"register median MIDI {timbre['register_midi_median']}")
    return {"family": family, "algorithm_idea": algo, "carrier_modulator_ratio": ratio, "mod_index": index,
            "envelope": shape, "feedback_0_to_7": feedback, "measured_notes": notes, "source_stem": stem}
