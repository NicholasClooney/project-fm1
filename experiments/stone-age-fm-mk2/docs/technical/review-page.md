# Review page

Local stdlib server plus one page for blind rating. Everything decodes to AudioBuffers and loops in sync, so switching is gapless at the same playhead.

Data dir (`--round N` = `scratch/rounds/roundN`; `--data-dir`, default `scratch/review`): `manifest.json`, the reference WAV, `candidates/*.wav`. Manifest: `{"window":{...},"reference":{"file"},"candidates":[{"id","file","kind","note","reference_only"?,"label"?,"stems"?:[{"name","file"}],"gain_db"?}]}`. All WAVs must share length and sample rate.

Written back: `mapping.json` (slot to candidate id, kept hidden from the page, stable across restarts) and `results.json` (ratings 1-5, tags, notes, `by_id`), saved after every rating. `--new` renames the old files and reshuffles.

Keys: 1-9, 0, Q W E T Y U I O P pick a candidate; R original; space play/pause; arrows previous/next; Shift+1-5 rate; Home restart. Stems: click a name to mute, "solo" to solo.

`public()` must never expose anything that differs by candidate kind: no per-slot gain or stems that reveal the kind, no ids, notes or flags. Keep gains in the manifest neutral (or match loudness in the WAVs). The waveform is always the original's timeline.
