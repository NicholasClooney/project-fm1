# EVE style

Play original half-time music with a sustained low pad and occasional high replies.

```sh
uv run engine.py --style eve --seed 14 --secs 120 --dry-run
```

Remove `--dry-run` to play. By default the engine loads the shared [organ voice](fm1-organ.md) into the RAM edit buffer: PC 1, PC 0, then all 155 writes, a one second wait, FX, then music. Held notes take no edits, so the swell comes only from velocity and new-note layering. On exit it releases notes, selects 1 then 0 and turns the filter, reverb and delay off. `--eve-program current` loads nothing and keeps the RAM voice already there. A number 0–127 selects that preset before FX. FX are sent after every program change. The style sends only the voice's parameter-change SysEx, RAM only, 35 ms apart.

The seed picks one of three organ variants (same 155 addresses, different operator levels or feedback): deep organ, darker, reedier. They are unheard so far.

The [favourites medians](../../profiles/eve.json) give a 53.835 BPM pulse. Each eight-beat phrase is a slow pad chord: the bass enters first, the two upper notes layer in, then peel off before the next chord. Velocity follows a cosine swell (Tidal bass's 16.34 dB spread) applied to each fresh attack. Chords stay on consonant minor-pentatonic voicings, with at most three quiet pulses and a 75% chance of one bright reply per phrase, about 0.6 new notes per second. Pitches stay within MIDI 32–60. See the [listening profiles](../research/eve-style-profile.md).
