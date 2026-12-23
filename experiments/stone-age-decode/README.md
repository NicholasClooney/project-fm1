# stone-age-decode

Turning the music of the old game Stone Age Online into notes, separate parts and the right instrument per part, one shortlisted track at a time, judged by ear.

## Status

Imported on 2026-12-23 from a one-day session in another Claude app. Ten tracks are on the shortlist.

| Track | State |
|---|---|
| t1 | v3.5, confirmed by ear as the base. v3.6 (bass and low keyboard as one voice) is pending review by ear: [research](docs/research/t1-v3.6.md) |
| t0 | v3 pending review by ear ([research](docs/research/t0-v3.md)); it scores below v2 in every section (higher is closer, 100 % = original against its own repeat). v2 was unfinished |
| t0 | v2, unfinished. User's ear, 2026-12-23: the drum layer cut from the original carries some of its vocal-like sound, so the drums are to be synthesized after t1's; the marimba-like struck instrument (bars 12 to 20, 25 to 28) is completely off and to be redone |
| f0, f1, d0, d1, d2, b0, b1, s1 | not started |

Drums and percussion are not rebuilt yet in an accepted version: both versions lay slices of the original recording under the recomposed pitched parts. Full recreations therefore stay local.

Imported 2026-12-25: a synthesized drum layer for t1 from a Claude Duet task (round 3, 127 voices and a note list, no recording in it). It scores above the two earlier kits and fails the check list in the low end; it is on the listening queue and **not yet judged by ear** ([research](docs/research/t1-duet-drums-r3.md)).
Drums and percussion are not rebuilt yet: both versions lay slices of the original recording under the recomposed pitched parts. Full recreations therefore stay local. A first rebuilt drum layer exists for t1, played from freely licensed samples and not yet judged by ear: [docs/research/t1-sample-drums.md](docs/research/t1-sample-drums.md).
Drums and percussion are not rebuilt yet: every version lays slices of the original recording under the recomposed pitched parts. Full recreations therefore stay local.

## What is here

- [handover/HANDOVER.md](handover/HANDOVER.md): the guide to the work so far, and the place to start.
- [handover/RESEARCH_LOG.md](handover/RESEARCH_LOG.md): the full record, with listening feedback per version.
- `handover/scripts/`, `handover/settings/`: every script and fitted setting, unchanged.
- [drums/](drums/README.md): drum layers rebuilt without the recording; so far t1 from Claude Duet, round 3.
- `settings/`, `midi/`, `tools/`: what was built after the import, such as t1 v3.6 (`tools/t1_v36.py`).
- `drums/t1-samples/`, `tools/t1_sample_drums.py`: t1's drum layer as a sample kit and note list, with the tool that plays it.
- [docs/](docs/README.md): how to restore a working folder, what stays out of Git, the macOS check, ideas.

## Try it

Git tracks scripts, settings, note lists and t0 analysis JSON directly. Run `git lfs pull` with Git LFS installed to fetch MIDI, `.syx` and `.vced` voices and the t1 v3.5 simulator bass FLAC (the only audio in Git). For a full restore you also need the ten original WAVs and local drum cuts. Follow [docs/technical/restore.md](docs/technical/restore.md).

## Contributing

Read [AGENTS.md](AGENTS.md) first. Keep original tracks, `GAME_AUDIO_*` drum cuts and every mix containing the drum layer local. Never commit `basstgt.pkl`, other pickles, `scratch/` or `work/`. See the [Git rules](docs/technical/git-exclusions.md).
