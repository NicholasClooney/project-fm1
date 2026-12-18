# StoneAge scenes

Generate original eight-bar loops with a bass pulse, broken chords and two short melodic motifs. Space remains the default.

Run `uv run engine.py --style stoneage --scene town --seed 11 --secs 60`. Choose town (default), field, battle or dungeon. Add `--dry-run` to inspect MIDI without connecting.

[Scene statistics](../../profiles/stoneage.json) supply BPM and chord changes per minute, rounded to half-bar positions. [Composition settings](../../stoneage.py) interpret the [listening guide](../research/stoneage-style-profile.md) with fixed scales, registers and rhythms. The seed generates new contours. The second four bars lift the motifs before resolving to the tonic.

One factory sound covers all three voices. Town and dungeon use the electric piano (PC 0) for chimes. Field and battle use organ (PC 1) with a four-bar swell or clipped attacks. These are approximations pending hardware listening. Each program change precedes filter and reverb setup. Bass and chords alternate eighths so only the lead can share an attack, staggered by 35 ms.

After changing the profile, run `uv run python -m unittest` to check attack rates, scheduling and note releases.
