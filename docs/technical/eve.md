# EVE style

Play original half-time music with a sustained low pad and occasional high replies.

```sh
uv run engine.py --style eve --seed 14 --secs 120 --dry-run
```

Remove `--dry-run` to play. The default program is 0. Use `--eve-program current` after loading an organ into the RAM edit buffer. This skips the opening program change. The engine applies its usual FX and resets to program 0 on exit, discarding the temporary voice. A numeric program (0–127) selects a preset before FX. The style sends no SysEx.

The [favourites medians](../../profiles/eve.json) give a 53.835 BPM pulse and a target of 2.15 new notes per second. Three notes hold for almost two bars while the fourth pulses or plays one higher reply per phrase. A seeded minor pentatonic arrangement stays within MIDI 32–60. Tidal bass's 16.34 dB spread sets the approximate number of velocity and cutoff steps over four bars. Actual loudness depends on the voice. See the [listening profiles](../research/eve-style-profile.md).
