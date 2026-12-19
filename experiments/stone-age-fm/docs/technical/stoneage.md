# StoneAge scenes

Generate original game music over a bass pulse. Space remains the default.

Run `uv run engine.py --style stoneage --scene town --seed 11 --secs 60`. Choose town (default), field, battle or dungeon. Add `--dry-run` to inspect MIDI without connecting.

Town draws on [sabgm_t1 statistics](../research/stoneage-style-profile.md) for a 24-bar D major loop at 100 BPM. The sparse opening builds to alternating low and high responses. Battle uses sabgm_b0 for 32 bars at 160 BPM in G minor, with short calls and longer bursts over a repeated bass. Each seed rearranges bar masks, then samples new pitches weighted by degree and remaining signed interval counts. Field and dungeon retain their eight-bar motifs.

The two [identified presets](../research/fm1-live-edit-experiments.md) cover all parts. Town uses bright electric piano (PC 0) with a short tail. Battle uses organ (PC 1) with a darker filter and clipped gates. These choices are unverified by ear. Program changes precede FX setup. At most two attacks share a slot, staggered by 35 ms.

Run `uv run python tools/compare_stoneage.py` for total variation distance over 64 seeds. Zero means identical counts after normalization. Bar agreement follows from reusing the histogram and says nothing about order or timbre.

After changing the profile, run `uv run python -m unittest` to check attack rates, scheduling and note releases.
