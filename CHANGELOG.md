# Changelog

## Stone Age t0: whoops extracted from the original, with leak numbers

`v0.128.0` · 2026-12-24 · Feature

- `tools/t0_whoops_extract.py` cuts the vocal-like whoops of bars 21 to 28 from the original three ways
  (Demucs vocals stem, the stem with a band limit and a gate, the stem cleaned with v3's drums as a model)
  and writes listening files, including v3 with the cleanest whoops added.
- Each method gets one leak number: what is left of the drums and the mallet against the whoops' own
  level. The stem cleaned with v3's drums is cleanest at -22.4 dB (plain stem -14.1 dB).
- Pending the user's ear; t0 v3 itself is unchanged and no audio is committed.

## Stone Age t0 v3: right instruments, no whoops

`v0.127.0` · 2026-12-24 · Feature

- t0 v3 has four pitched parts with their own voices: the flute-like lead, a new struck mallet (near pure
  tone with a pulse), a new plucked string part and the deep tuned drum as a bass line.
- The drum layer is cut only from the original's bars 1 to 4, so the vocal-like whoops are gone everywhere;
  `tools/t0_vocal_check.py` measures them at chance level in v3 (v2: full level).
- `tools/t0_v3.py`, `t0_v3_export.py` and `t0_v3_score.py` render, export and score it; the note list and
  MIDI are in `t0/v3/`. v3 is pending review by ear.
- On the handover score (higher is closer, 100 % = the original against its own repeat) v3 is below v2 in
  every section: 70.5 % against 102.4 % overall.

## Stone Age t0 long-triangle snippets start in the right place

`v0.126.1` · 2026-12-23 · Fix

- `tools/t0_marker_check.py` now cuts the two long-triangle snippets from 60.2 to 64.2 s, so they hold
  the whole tone of bar 26 instead of its last second.
- Whether that tone is the triangle or part of the mallet's long note is still open.

## t0 marker check as Track review notes

`v0.126.0` · 2026-12-23 · Feature

- `experiments/stone-age-decode/tools/t0_agent_markers.py` writes the t0 marker check as 13 notes the
  Track review page imports on t0's Original version, plus the same list as its "Copy all" text.
- The user's ear settled four doubtful spots: the held C is the flute's last note, marker 6 is the mallet,
  the on-beat strokes are the same shaker and the deep drum does not change.
- The long tone in bar 26 was listed at the wrong time and is re-measured; whether it is the triangle,
  and what to do with the vocal, are still open.

## t0 marker check

`v0.125.0` · 2026-12-23 · Feature

- The user's 8 ear markers for t0 are checked against the audio: t0 has eight instruments, not ten.
  The shaker enters at 5.22 s, and marker 4 is the same hand drums playing a fill.
- `tools/t0_marker_check.py` cuts a snippet for each doubtful spot and a rough FM sketch of the vocal whoops.
- The vocal is rated possible with effort, not easy. No doubtful spot has been judged by ear yet.

## Stone Age t0 instrument split

`v0.124.0` · 2026-12-23 · Feature

- `experiments/stone-age-decode/tools/t0_instrument_clips.py` cuts 26 local listening clips for t0's ten
  sounds (original, Demucs stem, band-limited) with an index page; the inventory is in
  `docs/research/t0-instrument-split.md`.
- The names are measured guesses not yet confirmed by ear, the drum loop is not split hit by hit,
  and t0 itself is not rebuilt.

## Missing hits in t1's sample drums

`v0.123.1` · 2026-12-25 · Fix

- The user heard fewer hits in our drums than in the original. Most of it was the review clip, which
  played one voice against a band that holds several drums; the clips now play the whole kit through
  the same filter as the original.
- `tools/t1_sample_onsets.py` counts hits per band and bar against the original. The note list gained
  second strokes 92 ms after the beat and other missing hits (1372 to 1713 notes). Missing hits went
  from 147 to 96; the thump under 88 Hz and hat strokes above 1.5 kHz are still short.

## Two-bar clips on the sample drum review page

`v0.123.0` · 2026-12-25 · Feature

- A single hit was too hard to judge, so each row of the review page now plays two bars of the sound
  in its rhythm: the original filtered to the sound's band, our sample alone on the same notes, an
  A/B file and the same bars with the other candidates. Single hits remain under a fold.

## Review page for t1's sample drums

`v0.122.0` · 2026-12-25 · Feature

- `experiments/stone-age-decode/tools/t1_sample_review.py` builds a static page with one row per
  drum sound: the original hit, our sample, an A/B file and up to two other ranked candidates, with
  a verdict, a note and a "Copy all" export. Its `serve` command plays on phones too.
- The page and its audio stay local because they hold game audio. No verdicts have been given yet.

## t1 drums from free samples

`v0.121.0` · 2026-12-24 · Feature

- t1's drum layer can be played from two freely licensed SoundFonts instead of slices of the
  recording: `experiments/stone-age-decode/tools/t1_sample_drums.py` with the kit and note list in
  `drums/t1-samples/`. The layer holds no game audio.
- In the t1 v3.6 mix it reaches 67% on the tone score, against 98% for the slice layer. Nobody has
  judged it by ear yet, and only t1 has a kit.

## Stone Age t1 v3.6: one low voice

`v0.120.0` · 2026-12-23 · Feature

- t1's 16 bar-start bass notes now play on the low keyboard voice with measured pitch slides, as one part, in
  experiments/stone-age-decode (`tools/t1_v36.py`, `settings/v36.json`, MIDI in Git LFS).
- The tone score is unchanged at 98%. v3.6 is pending review by ear, so v3.5 remains the base; the FM1 scoop
  voice is no longer used for t1.

## t1 drums rebuilt without the recording (Duet round 3)

`v0.119.0` · 2026-12-25 · Feature

- `experiments/stone-age-decode/drums/t1-duet-r3/` holds t1's drum layer as 127
  synthesized voices, a note list, a drum MIDI file and the script that rebuilds
  the audio from them. No game audio is in it.
- The research doc `docs/research/t1-duet-drums-r3.md` records the rebuild check,
  the scores (79.1% against 66.0% and 63.9% for the two earlier kits) and the
  check list, which fails it in the low end of bars 13 to 28.
- Not judged by ear yet: four items wait on the listening queue. The voices of
  bars 21 to 28 are not grouped into instruments.

## Rebuilt rounds replace their old queue items

`v0.118.0` · 2026-12-25 · Feature

- `tools/queue_import_m95.py <review> --round r2` adds the rebuilt two-bar review as new items and marks
  the earlier ones superseded. Nothing is deleted, and answers already given stay with the old items.
- The queue page hides superseded items and counts them apart. Tick "show superseded" to see them, greyed.
- Only the M95 import supersedes so far; `queue_add.py` has no flag for it.

## Confirm the agent's entrance marks instead of marking by hand

`v0.117.0` · 2026-12-25 · Feature

- `tools/entrances.py` marks every place in a recording where a new sound seems to enter and cuts two clips
  per mark: the moment in the mix, and only the bands that were new.
- The queue page's Entrances tab shows the marks on a timeline. Answer each with New instrument, Same as an
  earlier one (pick which) or Not new, and name it if you like.
- On t0 it gives 11 marks for the user's 8 markers: five of six entrance moments within 0.4 s, the mallet
  and plucked string share one mark that sits 1 s early, and four marks are extra.
- Tuned on t0 only. Two instruments entering together get one mark.

## Answer everything waiting for your ear from one list

`v0.116.0` · 2026-12-25 · Feature

- The track review site has a new page, `queue.html`: one list of what waits to be heard, each item with its
  mission, one question, a default, the files to play and A / B / same buttons with an optional note.
- Each answer is saved at once to a local file by the page's own server, with no pasting back. Copy all
  stays as a fallback and also carries answers the server could not save.
- Workers add an item with `tools/queue_add.py`; a round that failed its automatic check is still shown,
  with the result. `tools/queue_import_m95.py` puts M95's two-bar drum review on the list.
- `tools/verdicts_settle.py` copies settled answers into the ear-verdict ledger. A tmux-ask note to an
  item's owner is optional and off by default.
- An item's default is shown but not applied by itself yet.

## Stone Age decode: a check list per part

`v0.115.0` · 2026-12-25 · Feature

- `experiments/stone-age-decode/tools/check_part.py check` checks each part of a rebuild against the
  original and prints pass or fail with reasons: every missing or extra hit with its bar and step, hits
  that are too quiet, late hits, notes cut short, level and stereo per section, partials of the catalogued
  hit and the note count against the melody. Bars that play the recording are left out.
- It flags what the ear found and no earlier check did: the sample drums' low drum lacks hits of the
  original in bars 1 and 2 (the bottom octave, steps 10 and 12 missing, three more too quiet).
- On ten versions it agrees with the ear's verdicts (t1 v3.5 passes, synthesized and sample drums fail,
  t0 v3 fails more parts than v2). It misses the bass run of t1 v3.4 and the choked mallet of t0 v3.
  Limits and results are in `docs/research/part-check-results.md`. A pass is a filter, not proof.

## Stone Age decode: a score tested against the ear

`v0.114.0` · 2026-12-25 · Feature

- `experiments/stone-age-decode/tools/ear_score.py score` rates a rebuild against the original and prints
  its direction with every run: higher is closer. Bars that play the recording are left out of the total.
- `ear_score.py pairs` tests 22 measures on the six pairs of versions the user's ear has ranked. The old
  tone score and 17 others rank a pair wrongly or cannot tell it apart; the combined score uses the four
  that pass. Results are in `docs/research/score-calibration.md`.
- Still a filter, not proof: five ordered pairs are too few to validate a score, one of the versions is a
  reconstruction, and no measure here checks a single part.

## Review and copy notes beside the timeline

`v0.113.0` · 2026-12-23 · Feature

- Scroll notes independently on wide screens or find them below the timeline on phones. Tap an entry to seek and edit it.
- Copy all includes completed and open notes for the selected track and version in time order. If clipboard access fails, the page selects the text for manual copying.

## Edit and move timeline flags

`v0.112.0` · 2026-12-23 · Feature

- Tap a note or marker to edit or delete it in place. Escape cancels edits.
- Drag a flag with a mouse or finger to preview its time and bar where available. Release to save without interrupting playback or snapping to the grid.

## Mark new parts while listening to original tracks

`v0.111.0` · 2026-12-23 · Feature

- Tap New part here or press M to mark an entrance without pausing. Edit markers and exchange per-track notes as JSON.
- Add note opens at the playhead. Enter saves, Escape cancels, and Space controls playback outside text fields.
- Build the ten original recordings locally from private WAV files. Tracks without a bar grid show seconds only.

## t1 synthesized drums: noise hats and shaker, the roll, shorter tails

`v0.112.0` · 2026-12-24 · Feature

- Both hats and the shaker of t1's synthesized drum layer come from a small noise synth measured on the original's hits; an all-FM kit stays beside it for the real FM1.
- The three-stroke roll of the ringing drum in every even bar is in the note list.
- FM drum voices no longer ring on after the hit, and the layer's level matches the original within about 1 dB per band.
- Tone score of t1 v3.6 with the synthesized layer: 65% (all FM 58%, slices of the original 98%). Not yet judged by ear.

## t1 drums as FM1 voices and notes (in progress)

`v0.111.0` · 2026-12-24 · Feature

- t1's drum layer can be rendered from 16 FM1 (DX7) voices and a drum MIDI file instead of slices of the original recording.
- The drum pattern is detected from the original's onsets, and each sound can be compared alone with the original hit.
- Not accepted yet: the first full render was rejected by ear, see the research doc.

## Smoother track review playback

`v0.110.2` · 2026-12-23 · Fix

- Reduce waveform drawing time as the timeline scrolls. The reported slowdown over long sessions remains unconfirmed in headless tests.

## Listen without external font requests

`v0.110.1` · 2026-12-23 · Fix

- Track review loads IBM Plex Sans and Mono from the checkout. Use Git LFS to retrieve the fonts.
- Headless checks now locate the page relative to the tests. The existing click-position mismatch remains open.

## Review Stone Age Online rebuilds by ear

`v0.110.0` · 2026-12-23 · Feature

- Compare the original and individual instruments, loop bars and annotate notes in experiments/stone-age-track-review.
- The t1 v3.4 catalog needs local audio. The README explains how to restore it and add private versions.

## t1 bass from the FM1 voice file

`v0.109.0` · 2026-12-23 · Feature

- `experiments/stone-age-decode/tools/t1_bass_from_syx.py` renders t1 v3.5's bar-start bass notes on the simulator from a `.syx` or `.vced` voice, the MIDI file and the committed fit, at a fixed level. The cached bass render and the lost reference stem are no longer needed.
- `tools/t1_bass_compare.py` compares two bass renders note by note (level, overtones 1 to 3, onset, scoop). The new bass matches the cached one to 63 dB below the signal; figures are in `docs/research/t1-bass-from-syx.md`.
- The level is a constant measured from the cached render, and the files have not been judged by ear yet.

## Stone Age decode experiment

`v0.108.0` · 2026-12-23 · Feature

- New experiment `experiments/stone-age-decode/`: the handover guide, research log, scripts and
  fitted settings from the one-day session that decoded Stone Age Online tracks into notes, parts
  and instruments (t1 v3.5 confirmed by ear, t0 v2 unfinished).
- `tools/restore_check.sh` rebuilds a working folder and re-runs the guide's two checks; on macOS
  the t1 v3.5 and t0 v2 scores match the guide (`docs/research/mac-restore-check.md`).
- Audio, MIDI files, note lists and the drum cuts from the game recording are not in the
  repository, so the scripts run only with those local files and the original tracks.
- Eight of the ten shortlist tracks are not started, and drums are still slices of the original
  recording, not rebuilt notes.

## Hub picker asks for confirmation before any manual flash

`v0.107.0` · 2026-12-21 · Feature

- A .fwsc chosen with the file picker now also shows the four notices (room, overwrite, risk, reinstall) and stays locked until the user ticks "I have read this". Offline, a built-in copy of the notices is used.
- The Hub path shows the variant's `overwrites` as the impact (older files' `affects` still read). Host-tested only, not run on a device.

## Wi-Fi flasher: bootstrap for the Hub page, off-device logic measured

`v0.106.0` · 2026-12-21 · Feature

- The bootstrap build option takes `--hub`: the Hub picker page moves off the device, saving 13.6 KB of the app (5.1 KB packed). The Hub bootstrap app is within 4 B of the plain one.
- Moving the package parsing and CRC code off the device saves only about 60 B (size probe, not a safe design), and a page fix without reflashing needs an unpinned page, so the device keeps its checks.
- The research doc also records the transport options for a minimum flasher (Wi-Fi station and AP, BLE, USB MIDI), unmeasured.

## Hub picker shows where the flasher goes before installing

`v0.105.0` · 2026-12-21 · Feature

- The Hub picker page reads the reviewed placement list by package hash. Before Check package unlocks, it shows how much room the flasher takes, where, what it affects, the risk that the firmware overwrites it later and how to reinstall.
- Firmware without a reviewed placement is marked unverified, and firmware with no room is blocked. Host-tested only, not run on a device.

## Wi-Fi flasher can pick firmware from the Firmware Hub

`v0.104.0` · 2026-12-21 · Feature

- `build.py --hub` builds a flasher whose page lists FM-1 firmware from the Firmware Hub with a supported, unverified or unsupported verdict, downloads the chosen `.fwsc` and checks it in the phone's browser, then uploads it as before. The default flasher and the manual file picker are unchanged.
- Host-tested only (headless Chrome with a mocked Hub, dry and write). Not run on a device. The compatibility-list URL is a placeholder until it is agreed.

## Wi-Fi flasher: optional bootstrap page

`v0.103.0` · 2026-12-21 · Feature

- New build option `wifi/m79-flasher/bootstrap/build_bootstrap.py`: the device serves a 0.6 KB page that loads the UI from a hosted script with a pinned SHA-256. It saves 2,632 B (dry) and 2,688 B (write) of the app, about 1.2 KB when packed.
- Needs internet on the phone and a hosted file that never moves, so it is not the default and not recommended for v1. The default build is unchanged. Tested in headless Chrome with a mocked GitHub Pages; not tried on a device.

## Placement table overwrites field

`v0.102.1` · 2026-12-21 · Fix

- Each flasher slot in `placements.json` now says what the install overwrites ("nothing (reviewed free space)") and, separately, which data sits next to it. It replaces the old `affects` field, which read as if that neighbouring data was damaged.

## Wi-Fi flasher keeps itself after flashing new firmware

`v0.102.0` · 2026-12-21 · Feature

- New `wifi/m79-flasher` keep build (`build_keep.py`, unpacked variant): after the last sector the flasher rewrites itself into the slot `placements.json` gives for that firmware, verifies it and reports `kept` in the reply.
- A firmware without a placement is refused (409) unless the request carries `X-FM1-Keep: lose`. The same app can reinstall itself from a USB MIDI request (`FM1-REINSTALL-V1`).
- Host-tested only, nothing has run on a device. The packed variant is not built yet: the unpacked stub cannot copy its packed bytes from RAM.

## MB finds the Wi-Fi flasher in any per-firmware slot

`v0.101.0` · 2026-12-21 · Feature

- The bootloader's WIFI item tries four candidate slots and runs the first whose file matches its pin, so a flasher that moved with a firmware flash is still found. Cost 62 B, 1,062 B left of the budget.
- Host-tested and size-measured only. The pin and the slots are not flashed anywhere.

## Placement table notices

`v0.100.0` · 2026-12-21 · Feature

- `placements.json` now carries user-facing notices and, per flasher slot, its size, address range and the data stored next to it.
- New notes compare the front and the end of the VM and draft a reserved-range change for fm1-base. Nothing is proposed upstream yet.

## Phone can reinstall the Wi-Fi flasher over USB MIDI

`v0.99.0` · 2026-12-21 · Feature

- `wifi/m81-usbmidi/` holds a reusable JS module that picks the flasher slot for the installed firmware from `placements.json` and runs the flasher in RAM through MB v3.1's MIDI RUN (0x25). It patches a slot request into the app, so the flasher can write itself back.
- Host-tested against a simulated MB only. The flasher does not read the request yet (part B), and nothing has run on a device.

## Wi-Fi flasher placement table

`v0.98.0` · 2026-12-21 · Feature

- New `recovery/hub/report/placements.json` lists, per firmware package, the flash slot for the packed and unpacked Wi-Fi flasher, or why it is unsupported.
- Only AMB-1, FMini-1, Mutable Dreams (packed only) and Tidepool Sleep 3 have slots so far. Every other version needs a source review.

## Wi-Fi flasher can be packed to about 54 KB

`v0.97.0` · 2026-12-21 · Feature

- `wifi/m80-size/compress/pack.py` wraps a built flasher in a 372 B stub and an Upkr pack (the codec MB already uses): 98,464 B becomes 54,585 B (dry) and 94,312 B becomes 54,619 B (write). The app and MB code are unchanged; the packed file needs its own pin in the MB build.
- Measured and host-tested only (round trip of the unpacker, link for PI32v2, file layout). The stub has not run on a device, and the unpack time is an estimate.

## format the Sleep 3 flasher note as a list

`v0.96.1` · 2026-12-20 · Fix

## Wi-Fi flasher accepts the real Tidepool Sleep 3 package

`v0.96.0` · 2026-12-20 · Feature

- The flasher's package engine now takes any `FM-1_<id>` identity, a trailing `ota.bin` member (checked, never written) and the real file length. Only `flash.bin` sectors inside the allowed range are written.

## Flasher: Wi-Fi config record in the slot and an on-device session key

`v0.95.0` · 2026-12-20 · Feature

- The flasher can read its Wi-Fi name and password from a record in the slot's last sector, so an app loaded from flash by the bootloader no longer needs per-device patching. `wifi_config.py` makes the record, or the whole slot image, from a wifi.txt path.
- With no key patched in, the app makes the session key from the chip RNG and shows it in the QR code. The launcher's patched values still work for run-ram.
- Host-tested only (record format, defects, key source, slot stays write-protected). Not run on a device.

## Bootloader WIFI item for the Wi-Fi flasher

`v0.94.0` · 2026-12-20 · Feature

- `wifi/m79-mb-wifi-menu/` holds a patch and overlay for m-bootloader v3.1 that add a WIFI menu item on the FM-1. It copies the flasher app from a fixed NOR slot at 0xB9000 to RAM 0x01C30000, checks its length, SHA-256 and CRC against a pin in the build, and runs it. A refusal stays in the menu and nothing is retried.
- The packed boot is 15,130 B of 16,112 B (982 B left). REC still goes to the ROM first.
- Tested offline only (host and boot simulator tests). Nothing was run on a device, and the committed state pins no app, so the item refuses until a release build pins the flasher.

## Wi-Fi flasher app for Tidepool Sleep 3 (dry run by default)

`v0.93.0` · 2026-12-20 · Feature

- New `wifi/m79-flasher/`: a standalone RAM flasher built on the phase35 Wi-Fi stack and the phase3 sector protocol. The default build is a dry run that reads flash and reports the sector plan. `build.py --write` makes the real-write build.
- Every flash call passes a range guard: only `[0x4000, 0x93000)` is writable; the boot area and the flasher's own slot `[0xB9000, 0xD9000)` are always refused.
- Verified with host tests only (guard edges, bad packages, dry run vs write, interrupted writes recovered by re-upload). Not built for PI32v2 and never run on hardware.

## Confirm an upload even if the phone never finishes the reply body

`v0.92.1` · 2026-12-20 · Fix

- The device now repeats the receipt in `X-FM1-Bytes` and `X-FM1-CRC32` response headers. The page confirms from them as soon as the headers arrive, and shows a mismatch if the body later disagrees.
- The final screen no longer says "WiFi lost" after a normal REC (it says "Radio off"), and its counters now count one transfer instead of the whole session.
- Verified offline with host and browser tests. A phone that stalls on the body is unconfirmed on hardware.

## M78 minimal boot stage, RAM test and Mac sender

`v0.92.0` · 2026-12-20 · Feature

- Variant E of the minimal BLE stage is now tracked code in `ble-boot/m78-minimal-boot/` and packs to 16,112 B, room 0. Adding the GATT discovery a Mac needs puts it 194 B over.
- A RAM test image for `m-flasher run-ram` at 0x01C30000 runs the stage's own ATT and SHA-256 code against a stub payload and shows five colour bands on the screen. It never touches flash and never jumps into the installed app.
- `host/send.py` is the Mac sender (bleak) with a tested chunking and SHA core; `audit.py` checks that no flash erase or write path is reachable.
- Still missing: there is no physical BLE radio backend in the repo, so the image does not advertise yet. The device script covers the RAM self-test only.

## Read TCP counters after a failed upload

`v0.91.0` · 2026-12-20 · Feature

- The Phase 3.5 image keeps the TCP counters, the longest screen-redraw stall, the reply and FIN state and the reason the session ended. It shows them on the final screen and writes one RAM log line.
- A first row says `result OK` or `result FAIL <cause>` from the upload, receipt and FIN state.
- REC now shows the final screen first. Press REC again to leave.
- Verified offline: host tests for the counters and a PI32v2 link. Hardware behaviour is unconfirmed.

## Show the session key in the terminal

`v0.90.0` · 2026-12-20 · Feature

- `rust-poc/phase2/launch.py` prints `Session key: XXXXXXXX` and the URL fragment on both a dry run and `--run`, so the page can be opened by hand when the QR does not scan. The key goes to stdout only, never to a file.
- A dry run builds its own key. `--run` builds a new one and prints that one.

## One launcher, with a random session key

`v0.89.4` · 2026-12-20 · Fix

- The root `launch.py` left the placeholder session key `00000000` in the image, so the QR carried it and every upload got 403. It is removed. `rust-poc/phase2/launch.py` is the only launcher: it writes a random key, refuses an all-zero one and finds the macOS M-Flasher app.
- The Phase 3.5 image shows “No session key” instead of a QR if its key is still zero. Run `python3 rust-poc/phase2/launch.py wifi.txt`, with `recovery.app` beside it.
- Checked offline only. No device was involved.

## Show when the FM1 has queued an upload receipt

`v0.89.3` · 2026-12-20 · Fix

- Phase 3.5 sends the exact HTTP response length so the browser can identify a complete receipt before connection close.
- The display says “Reply queued” once local TCP accepts the response. Browser receipt still needs confirmation on the phone.

## Reject expired virtual BLE sessions before handoff

`v0.89.2` · 2026-12-20 · Fix

- The offline bridge checks the supervision deadline at shutdown and rejects repeated starts before any I/O.
- The virtual central can receive one final termination reply after staging is invalidated. Physical packet transfer remains blocked.

## Keep the FM1 address visible during uploads

`v0.89.1` · 2026-12-20 · Fix

- The upload footer keeps the IP beside the byte count. After Wi-Fi loss the probe clears session state and turns the radio off before waiting for REC with the last result visible.
- Verified offline only. Hardware behavior remains unconfirmed.

## Inspect simulated upload timing offline

`v0.89.0` · 2026-12-20 · Feature

- Run the optional phase35/usb-debug host probe and read-only monitor to compare body consumption, reply and close timing.
- USB transport and WiFi coexistence remain unverified. The default package is unchanged.

## Follow an upload on the FM1 screen

`v0.88.0` · 2026-12-20 · Feature

- The Phase 3.5 probe keeps the QR visible and shows consumed bytes, idle seconds, CRC32, reply status and abort reasons until the next accepted upload.
- Reply Done means the device queued the receipt. Only the browser can confirm it arrived. Hardware performance remains unverified.

## Compare seven Wi-Fi upload sizes

`v0.87.0` · 2026-12-20 · Feature

- Try 256, 512 and 768 KiB or one byte below 1 MiB alongside the existing presets and local file option.
- See whether the browser timed out sending or waiting for a device receipt. The cause of the 1 MiB hardware wait remains unknown.

## Cancel stale uploads when the QR session or selection changes

`v0.86.1` · 2026-12-20 · Fix

- A new QR session clears the previous selection and receipt. Missing, placeholder or malformed session keys prevent sending.
- Changing the file or preset invalidates pending reads, progress and replies, even for files of equal size. Sending again requires a new tap.

## Test a Wi-Fi transfer with generated data or a selected file

`v0.86.0` · 2026-12-20 · Feature

- Choose 4 KiB, 200 KiB, 1 MiB or a local file from 1 byte to 1 MiB. Sending requires a separate tap.
- Follow upload progress, speed and elapsed time, cancel or retry from zero, and check the byte count and CRC32 against the reply.
- HTTP exposes the data and session key to observers on the LAN. Use non-sensitive data on an isolated network. Hardware testing remains pending.

## Verify variable-length uploads up to 1 MiB

`v0.85.0` · 2026-12-20 · Feature

- The RAM probe returns the actual byte count and CRC32 for authenticated streams of 1 to 1,048,576 bytes.
- It discards the body as it arrives. Hardware validation is still pending.

## Report incomplete probe requests promptly

`v0.84.2` · 2026-12-20 · Fix

- Return HTTP 400 when the sender closes partway through a request header, even with unread TCP data.
- Complete 4 KiB transfers still receive their checksum after a half-close. Verified in memory with the device TCP code.

## Detect a closed sender with buffered header bytes

`v0.84.1` · 2026-12-20 · Fix

- The 4 KiB probe can distinguish a peer FIN from a drained receive ring, so HTTP can identify incomplete headers promptly.
- Backup 02 and its EOF behavior are unchanged. Device testing remains pending.

## Check a 4 KiB transfer from the Phase 3.5 browser page

`v0.84.0` · 2026-12-20 · Feature

- Send generated bytes with the QR session key and check both the returned count and CRC32.
- Tested on loopback with a phone-sized browser. Physical Wi-Fi and QR scanning remain unverified.

## Verify a 4 KiB upload in RAM

`v0.83.0` · 2026-12-20 · Feature

- The Phase 3.5 receiver checks the current QR key and returns a byte count and CRC32 without keeping the body.
- Host and offline link checks cover the experiment. Device behavior remains unverified.

## Compare two Loader budgets offline

`v0.82.0` · 2026-12-20 · Feature

- Compare 88 and 52 KiB across the cached Hub catalogue, separating VM capacity from reviewed windows. No installation is approved.

## Compare Loader placement by Hub version

`v0.81.0` · 2026-12-20 · Feature

- Compare the largest continuous candidate and 32, 64 and 80 KiB start counts for the Hub Top 10, including install totals and blockers.
- Source estimates remain provisional. Unscreened layouts stay unknown and no install is authorized.

## Offline evidence for per-firmware Loader screening

`v0.80.0` · 2026-12-20 · Feature

- Keep all 530 Hub entries and known installation counts separate from nine source profiles.
- Limit Top 20 estimates to reviewed windows. Source equivalence and installation remain unverified.

## Compare slim and full Loader placement budgets offline

`v0.79.0` · 2026-12-20 · Feature

- Inspect candidate runs and transition warnings in gaps.py, with separate strict and provisional Hub counts and install weights.
- Package compatibility and boot discovery remain unverified. No installation is authorized.

## Retry a simulated FM-1 install in the browser

`v0.78.0` · 2026-12-20 · Feature

- Check a generated package, confirm the simulated range and follow sector verification in the Phase 03 loopback demo.
- Repeat the check after interruption. Only a mock array changes. Hardware installation and persistent recovery remain untested.

## Rehearse interrupted FM-1 updates on synthetic memory

`v0.77.0` · 2026-12-20 · Feature

- Phase 03 checks a synthetic single-member package before applying verified sectors to a host array. Tests cover interrupted transfers, torn writes and replay after simulated external reload.
- No hardware is accessed. Checksums cannot prove authenticity or boot compatibility, and real rescue access remains unverified.

## t0 window comparison: Mix7 with only Air or only Dry replaced, and a per-note MIDI check

`v0.76.0` · 2026-12-20 · Feature

- `tools/m40_compare.py` builds a 20 s file (original, Mix7, Mix7 with FM Air, Mix7 with FM Dry) plus per-layer solo, in-mix and muted files; `tools/m40_midi_check.py` flags octave pairs, harmonics and weak notes per beat without deleting any; `tools/m40_gm_diff.py` compares Mix7 and the old GM with numbers; `tools/m40_page.py` writes a plain page. See `docs/technical/window-compare.md`.
- All checks are numeric, nobody has listened yet; audio stays in gitignored `scratch/`.

## Scorer calibrated to pairwise listening

`v0.75.0` · 2026-12-20 · Feature

- `tools/calibrate_scorer.py` fits axis and MERT L8 weights to the pairwise answers (Bradley-Terry, ridge) and reports leave-one-out agreement against the current scorer.
- `tools/calibrated_search.py` rescoring, mutation and MERT rerank of cached evaluations; `embed/pairwise_vectors.py` embeds the pool clips.
- With 24 decisive answers the fit is noisy; treat the weights as a hint, not a result.

## FM-1 RAM portal: Backup 02, slim loader sizing and Hub screen

`v0.74.0` · 2026-12-20 · Feature

- Adds the patched m-apps source tree and the Backup 02 release folder (`rust-poc/`), slim loader sizing, the older A-E size bench, Hub catalogue screen, checks and the offline image analyzer under `experiments/fm1-ram-portal`.
- Hand-off, `tp/` diff, slim and Hub findings are in the experiment's `docs/`. No recovery.app, binaries or music archives are committed; Backup 02 is only host-simulated, not verified on a device.

## FM-1 RAM portal lab imported

`v0.73.0` · 2026-12-20 · Feature

- New experiment `experiments/fm1-ram-portal/`: a RAM-only recovery and Wi-Fi portal for the FM-1 with a QR code of the device URL, host tests, radio-sizing and upstream probes, and a flash-layout note on the 64 KiB recovery region.
- `recovery.app` is not included; rebuild it from step 5 of the experiment README. Not verified on a physical device.

## Tidepool panel lock skips the Blank Canvas

`v0.72.1` · 2026-12-20 · Fix

- The EDIT hold that locks the panel no longer works on the Blank Canvas: there EDIT held keeps showing the delete picker, however long it is held.
- The lock still works on the preset banks' play screen. Host simulator only: not tried on a real FM1.

## Tidepool panel lock

`v0.72.0` · 2026-12-20 · Feature

- Hold EDIT for 1.5 seconds on the normal play screen to lock the panel: the music (and Bluetooth audio) keeps playing, every key light and the screen backlight go off, and all input is ignored. Hold EDIT again for 1.5 seconds to unlock; lights and screen come back as they were.
- Not available on the Bluetooth page, HOME config, recording mode or Sleep's menu, where EDIT is unchanged. A short EDIT, and EDIT held with a key to delete a canvas loop, still work. Host simulator only: not tried on a real FM1.

## Sleep knobs react to every turn

`v0.71.0` · 2026-12-20 · Feature

- Sleep menu knobs and OCT +/- now move on one common 0-100 scale, so turning back at either end of a row responds on the first click instead of after the overshoot was unwound. Fast spins no longer skip stops.
- The Sleep menu's bottom line shows the last turn and its value (for example K2 +1, VALUE 100). The loop effect knobs use the same scale. Host simulator only: the real FM1 knob problem is not confirmed fixed.

## Choose the autosave delay

`v0.70.0` · 2026-12-20 · Feature

- In the HOME Config screen, turn SELECT to pick how long Tidepool waits after the last edit before saving: 1, 2, 3, 5, 10, 15, 30 or 60 seconds (default 2). OCT +/- still switches autosave on or off, HOME applies the choice and exits.
- The delay is stored with the autosave switch, so it survives a restart. Host simulator only: not tried on a real FM1.

## Tidepool sleep timer

`v0.69.0` · 2026-12-20 · Feature

- Hold GLO for one second during normal playback to open a Sleep menu: K1 sets the screen (black or 25/50/75/100%), K2 the key lights, K3 the timer (off or 1 to 120 minutes), K4 the fade-out (1 to 10 minutes, counted inside the timer). SELECT picks a row, OCT +/- edits it, GLO or HOME applies.
- At the end the sound fades out and stops, the screen goes black and the lights go off; the unit stays on. The first key press only wakes it, then PLAY resumes. Sleep settings last until the next power-up.
- A short GLO press in Blank Canvas still leaves recording mode; entering recording cancels the timer. Host simulator only: not tried on a real FM1.

## Tidepool fork stays in sync automatically

`v0.68.0` · 2026-12-20 · Feature

- A GitHub Actions workflow now rebuilds the fork's main as upstream plus our Tidepool commits whenever `firmware/tidepool` changes on `main`.

## Dry fit review fixes

`v0.67.1` · 2026-12-20 · Fix

- `axes.dryfit --rank-bank` writes `scratch/axes/rank_bank.json` so the stage 1 table is reproducible.
- `factory_bank.decode` fails when the file pins no sha256 unless `--allow-unpinned` is given.
- Docs: drop agent names, link timbre-targets.md, and clarify that held-out windows check the stem-driven candidates.

## Dry voice fit and FM1 factory bank seeds

`v0.67.0` · 2026-12-20 · Feature

- `axes/dryfit.py` fits the voice to partial tracks (levels over time, detune) of the averaged single-note targets, validated on held-out pitches (13.8 to 7.2 dB on train, 6.9 held out); `axes/stage2.py` then searches only space.
- `axes/factory_bank.py` decodes the FM1 V15 factory bank (128 DX7-format voices) from the vendor's open source, hash-checked, as seeds with a provenance README.
- The voice that fits the averaged notes is far from the Demucs stem and the reverse; see docs/technical/per-axis-scores.md. Reruns of the axes search and refreshed candidates are in the same doc.

## M30 review fixes for stone-age-fm-mk2

`v0.66.1` · 2026-12-20 · Fix

- `uv run python -m unittest` in the experiment passes again: the embed tests skip themselves outside the embed venv.
- Every downloaded weight and code file is now sha256-pinned and checked; the MERT code files were unpinned before.
- Scripts that read sibling worktrees (`targets.build`, `degrade.dataset`, `tools/build_pairwise_pool.py`) take flags or environment variables with the old paths as defaults; the layout is documented in `docs/technical/toolchain.md`.
- Doc fixes: the embedding benchmark wording and variant count, a stale degradation-dataset sentence, and internal agent names removed from the per-axis notes and the changelog.

## Phone pairwise review

`v0.66.0` · 2026-12-20 · Feature

- New `python -m review.pairwise` page: two 3 s stereo clips against the original, tap A, B or Same; a Bradley-Terry fit picks the next most informative pair and shows a live ranking, results saved to `scratch/pairwise/results.json`.
- `tools/build_pairwise_pool.py` builds the pool from the one-axis candidates, top candidates of earlier rounds and degraded anchors. See docs/technical/pairwise-review.md.
- Not done: the user's ratings; clips are not loudness matched on purpose.

## Per-axis scores and a Pareto layer search

`v0.65.0` · 2026-12-20 · Feature

- New `axes/` package scores a layer against the Demucs 'other' stem on four separate axes (notes, timbre, space incl. stereo side energy and L/R correlation, level) and `python -m axes.search` optimises each axis separately plus a Pareto front, cached under `scratch/axes/`.
- Layers render in stereo (pan, hall reverb with adjustable width). `axes.pick` chooses a balanced base and variants that differ on one axis by a clear step, adds the basic-pitch transcription match and held-out window scores.
- Not done: fit from averaged single notes, FM1 factory preset seeds, partial-track fit of the dry voice. See docs/technical/per-axis-scores.md.

## Degradation dataset and per-axis distance heads

`v0.64.0` · 2026-12-20 · Feature

- New `degrade/` package in stone-age-fm-mk2 renders the t0 window and the synthetic anchor with known damage (wrong notes, muddy, harsh, thin, dry, level, timing, stereo width, pan) at six severities: 13,802 stereo 44.1 kHz clips, features cached under scratch.
- Per-axis ridge heads rank each damage type; held-out axis accuracy 0.995 on unseen seeds, but they transfer poorly between sources.
- The synthetic anchor is still mono, so it has no width clips; see docs/technical/degradation-dataset.md.

## Averaged timbre targets for stone-age-fm-mk2

`v0.63.0` · 2026-12-20 · Feature

- New `targets/` package: finds repeated onsets of the same note across the 26 tracks, aligns them to the sample, averages them with equal weight per track and masks by coherence, writing stereo single-note wavs under `scratch/targets/`.
- `docs/technical/timbre-targets.md` records the format, the method and a provenance table per pitch. Only 8 of 34 pitches are graded good; the targets are a cross-track consensus and have not been listened to.
- `embed/target_check.py` tests whether MERT or spectral distances find held-out t0 notes with these targets (no better than chance).

## Embedding benchmark for the stone-age-fm-mk2 ratings

`v0.62.0` · 2026-12-20 · Feature

- New `embed/` package in `experiments/stone-age-fm-mk2`: loads every rated candidate of rounds 0 to 5, embeds them with CLAP and MERT, and reports the Spearman of each distance-to-original metric against the ratings (`python -m embed.benchmark`).
- Pinned, hashed lock for an isolated embed venv (`tools/requirements/embed.txt`) and scripts that fetch the weights at pinned revisions, check sha256 and convert them to safetensors.
- Findings in `docs/research/embedding-benchmark.md`: MERT layer 8 is the best lead; the STFT baseline is weak and flips sign in rounds 3 and 4. Research only; MERT's licence forbids shipping it.

## Voice search scored through the r4-08 reverb

`v0.61.0` · 2026-12-20 · Feature

- `candidates/search_other_reverb.py` restarts the 'other' stem voice search from the top 20 points, scoring each point after the hall reverb, with a wall cap and a plateau stopper.
- `candidates/build_round9.py` ranks the best points with the ear model against r4-08 and builds a review round when any beats it.
- The run plateaued at loss 1.1824 and no point beat r4-08 on the ear model, so no round was built. See docs/technical/reverb-voice-search.md.

## Reverb sweep and round 5 candidates

`v0.60.0` · 2026-12-20 · Feature

- `candidates/sweep_reverb.py` scores 289 reverb and gain cells around r4-08 (ear model plus high-band, tail and mud match) and `build_round5.py` builds a review round from the best, with the control and a synthetic-anchor variant; see docs/technical/reverb-sweep.md.
- Each cell is labelled by whether the FM1 reverb and filter CCs could reproduce it, all unverified on hardware. Round 4 ratings are in docs/research/round4-ratings.md.

## FM drums and bass fitted to the t0 stems

`v0.59.0` · 2026-12-20 · Feature

- `candidates/synth_drums_bass.py` searches emu FM voices for three drum classes and the bass against the Demucs stems and rebuilds c06 with them; see `docs/research/synthetic-anchor.md`.
- The fit is slightly worse than the sample parts (drums loss 2.09 against 1.79). The Dry part is still sample audio.

## Layer rounds no longer overwrite rounds 3 and 4

`v0.58.1` · 2026-12-19 · Fix

- `candidates.build_rounds` now builds rounds 5, 6 and 7 (default `--rounds 5 6 7`, output `scratch/rounds/round5` to `round7`), because rounds 3 and 4 belong to `build_round3.py` and `build_round4.py`.

## Level and space for the high FM layer

`v0.58.0` · 2026-12-19 · Feature

- The layer level is now fitted to the original's high-band energy, and reverb and delay are searched (`candidates/space.py`, `search_space.py`); round 4 (`build_round4.py`) puts 8 audibly different variants on the c06 anchor.
- Round 3 ratings and the diagnosis are in docs/research/round3-ratings.md; which space settings the FM1 can reproduce is in docs/technical/level-and-space.md, all unverified on hardware.

## Ear model for ranking candidates

`v0.57.0` · 2026-12-19 · Feature

- `tools/ear_model.py` fits a small ridge model on the blind ratings (25 so far) from features against the original and ranks a folder of candidates with a CLI; features are cached.
- Leave-one-out Spearman is 0.52, so it only ranks and prunes. It never judges quality.

## Review page: A/B and high band only

`v0.56.0` · 2026-12-19 · Feature

- An A/B button switches between the original and the candidate you were last on, at the same playhead, with no restart (key `B`).
- A "High band only" toggle (key `H`) plays everything, original and candidates alike, through the same 1 kHz high-pass (two biquads, 24 dB per octave).
- Both are big touch targets; old rounds work unchanged. Checked with `node --check` and the review tests only, not on a real phone.

## Layer search and rounds 4 to 6 for the Stone Age FM experiment

`v0.55.0` · 2026-12-19 · Feature

- `candidates.search_other` searches FM layer parameters against the Demucs `other` stem; `candidates.build_rounds` builds three review rounds of anchor plus one layer, V7 notes next to transcribed notes. See `experiments/stone-age-fm-mk2/docs/technical/layer-rounds.md`.
- The review page is easier to use on a phone: larger touch targets, audio unlock on tap including iOS silent mode.
- Still depends on `candidates/search.py` from another branch.

## Per-note timbre numbers for every transcribed stem

`v0.54.0` · 2026-12-19 · Feature

- `tools/timbre_stats.py` writes `scratch/timbre/timbre_stats.csv`: spectral centroid, attack, decay and harmonic ratios for each cleaned note of the other and bass stems of all 26 oggs. Resumable; numbers only, no clustering yet.

## Fix MIDI tempo and WAV scaling in the transcription tools

`v0.53.1` · 2026-12-19 · Fix

- `read_notes` no longer adds a 500000 us tempo when the file sets one at tick 0, so note times are right for non-120 BPM files.
- `read_wav_mono` scales int16 and int32 wavs by their own range; the cleanup cache key now includes a VERSION.
- The crosscheck table now matches the stems actually used (50 notes in the t0 window, not 54).

## Clean transcribed notes by script and compare them by ear

`v0.53.0` · 2026-12-19 · Feature

- `tools/cleanup_notes.py` snaps note onsets to stem onsets, drops octave and twelfth duplicates and applies a velocity threshold, cached per stem for all 26 stems; `tools/compare_v7.py` reports matched, extra and missing notes against V7.
- On t0 the clean-up trims extra notes (18 to 15) but fixes no wrong pitches. `candidates/build_round3.py` queues a listening round (raw, cleaned and V7 notes on the c06 anchor). See docs/technical/note-cleanup.md.

## Transcribe all 11 StoneAge sources and check them against V7

`v0.52.0` · 2026-12-19 · Feature

- `tools/transcribe_all.py` runs Demucs and basic-pitch over every source ogg (cached, resumable); `tools/crosscheck.py` scores the t0 window against the V7 MIDI and writes per-layer note files.
- Results: Air and Dry onsets are mostly found but with many extra notes; the bass stem does not match V7. Cross-ogg repeats are unproven. See docs/technical/transcription-crosscheck.md.

## Review page on a phone

`v0.51.0` · 2026-12-19 · Feature

- Narrow screens get one column, bigger buttons for the reference, play, ratings and tags, and no keyboard hints.
- Audio starts on the first tap (AudioContext resume plus a silent looping audio so iOS plays with the ring switch on silent); switching candidates by tap keeps the playhead.
- Checked at 390x844 in headless Chrome: no script errors, no horizontal overflow. Not tried on a real iPhone.

## Review page keeps stale data and rejects bad posts

`v0.50.1` · 2026-12-19 · Fix

- A mapping that no longer matches the manifest now renames `mapping.json` and `results.json` with a timestamp instead of overwriting the results.
- A POST whose body is not a JSON object returns 400.

## Round-aware review page

`v0.50.0` · 2026-12-19 · Feature

- `uv run python -m review --round N` reads `scratch/rounds/roundN` and keeps ratings and the hidden mapping per round; the page shows the round number.
- Without `--round` it still uses `scratch/review`.

## Review page rates every candidate

`v0.49.1` · 2026-12-19 · Fix

- Every candidate is now blind-rateable on the review page; `reference_only` is only recorded in `results.json`.
- The data dir may keep `manifest.json` and the WAVs inside `candidates/`. The page also answers `/favicon.ico` with 204.

## Blind review page for stone-age-fm-mk2

`v0.49.0` · 2026-12-19 · Feature

- New experiment `experiments/stone-age-fm-mk2` with a local blind review page: gapless switching between candidates and the original, 1-5 ratings, tags and auto-saved results.
- Not yet tested in a browser; run it with `uv run python -m review` from the experiment folder.

## Tidepool: browser emulator with Bluetooth demo devices, one-file bundle

`v0.48.0` · 2026-12-19 · Feature

- The browser emulator lists two demo Bluetooth devices, so the FX page can be tried without an FM1. `scripts/tidepool-build.sh web` builds it and `bundle` packs it into one offline HTML file.
- Built with Emscripten 7.0.5 and bundled into one offline HTML page; the page was not opened in a browser and has no screen reader voice.
- `scripts/tidepool-build.sh installer` would make the WebMIDI installer page from a release package, but the device firmware build was skipped, so the installer is untested. Nothing was flashed.
- Needs Emscripten on your PATH, which this repo does not install for you.

## Tidepool: per-scene loop memory, autosave and a config screen

`v0.47.0` · 2026-12-19 · Feature

- Each scene remembers the loops you picked by hand (settings format TDP9, TDP8 still read). After a power cycle they come back armed and wait for PLAY.
- Edits save by themselves two seconds after the last change, not while switching scenes or recording. A short press of HOME opens a config screen where OCT +/- turns autosave on or off; a long press of HOME still plays the surprise mix.
- Autosave works on a real FM1 (confirmed by the user's hardware test).

## Tidepool: A2DP Bluetooth audio on the FX button

`v0.46.0` · 2026-12-19 · Feature

- On the normal play screen, FX opens a Bluetooth audio page: it scans, OCT +/- picks a device, SAVE connects, FX leaves. SEL rescans, EDIT lists saved devices, ENV turns Bluetooth audio off.
- The firmware now builds against a newer fm1-base (Bluetooth audio stack, own BLE stack, packed RAM layout).
- Only checked in the host simulator, with a stand-in Bluetooth device. Not flashed to an FM1: sound, pairing, power use and long play are untried on hardware.

## Tidepool firmware imported into firmware/tidepool

`v0.45.0` · 2026-12-19 · Feature

- `firmware/tidepool` holds the upstream Tidepool ambient loop firmware for the FM1, exactly as upstream revision 3c2e588. Its `base` folder is the fm1-base submodule, so clone with `--recursive`.
- Nothing is built or flashed from it yet; later commits add Bluetooth audio, autosave and a browser emulator.

## build blind round 4 with opaque slots and a private mapping

`v0.44.0` · 2026-12-19 · Feature

## decompose the opening hit into layers and synthesize them

`v0.43.0` · 2026-12-19 · Feature

## Blind listening page for phones, dark by default

`v0.42.0` · 2026-12-19 · Feature

- The blind listening page (`tools/m23_1/blind/`) is now a single column with 48 px or larger tap targets for play, loop and rating, no horizontal scroll, and a 17 px base font.
- Dark theme by default. Playback starts on tap in iOS Safari: the AudioContext is resumed and a silent inline audio element is started inside the tap, so it also plays with the ring switch on silent.
- Slot mapping, clips and results path are unchanged, so an ongoing test is not reshuffled. Not yet tried on a real iPhone; checked in headless Chromium at 390x844.

## Blind test 3: G against G with the hybrid synth click

`v0.41.0` · 2026-12-19 · Feature

- `tools/m23_1/blind/make_test3.py` builds a blind test of the original opening against G and G with its click replaced by the hybrid-balanced synth (click layer only, no sub).
- Listening results are not recorded yet.

## Blind test 2: synth renders against G

`v0.40.0` · 2026-12-19 · Feature

- `tools/m23_1/blind/make_test2.py` builds the second blind test: the original first hit as reference, G's own hit as anchor and three synth renders picked by measured quality, all at equal loudness.
- The blind-1 result is recorded in `docs/research/m23-1-g-vs-latest.md`.

## As-heard latest in blind test 1

`v0.39.0` · 2026-12-19 · Feature

- `make_test1.py` adds the shipped latest, as the user heard it, as a third candidate next to G and the single-soft-clip latest.

## Blind test 1 for the Marinas opening

`v0.38.0` · 2026-12-19 · Feature

- `tools/m23_1/blind/make_test1.py` builds a loudness-matched, time-aligned blind test of the original, G and latest for the pre-flute opening.
- The blind page gains loop preset buttons from the manifest and a `--host` option for opening it from a phone.

## First-hit resynthesis models

`v0.37.0` · 2026-12-19 · Feature

- `tools/m23-1/synth/` fits modal, additive, FM, noise plus resonator and hybrid models to the first hit of `sabgm_t0`, four versions each, and renders them with an index and a blind-page manifest (see docs/research/m23-1-synth-models.md).
- Renders come from small parameter files only; no sample playback. They are scored on several metrics but not yet judged by ear.

## Marinas G vs latest audit

`v0.36.0` · 2026-12-19 · Feature

- Adds `tools/m23_1/audit/` (parameter diff, loudness and dynamics descriptors, instrument and group rollback renders, scorer blind-spot checks) and the report `docs/research/m23-1-g-vs-latest.md`.
- Measured only; no listening verdict. Renders stay in git-ignored `scratch/m23-1-out/audit/`.

## Labelled listening set for the opening percussion

`v0.35.0` · 2026-12-19 · Feature

- Adds `tools/m23_1/listen/` which builds RMS-matched WAVs of the opening (original, separated percussion and bass, candidate voices, single hit, repeated hits, residual) and plots (waveform, spectrogram, band decay tracks) with a `LISTEN.md` index marking each file extracted, separated or synthesized.
- Audio and plots stay in `scratch/` and are not committed; plots need matplotlib in a separate venv.

## Source analysis of the sabgm_t0 opening

`v0.34.0` · 2026-12-19 · Feature

- Adds analysis scripts under `tools/m23-1/analysis/` and a report, `docs/research/m23-1-source-analysis.md`, on how the first hit is built.
- Finds a fixed percussive sample replayed at constant speed over a separate bass tone; instrument names remain unverified.
- Audio outputs stay in `scratch/` and are not committed.

## Blind-listening page for percussion candidates

`v0.33.0` · 2026-12-19 · Feature

- `tools/m23_1/blind/` serves a local page that plays the original reference and shuffled, loudness-matched candidates A/B/C/D with gapless switching, a short-segment loop, ratings, ranking and notes saved to JSON next to the manifest. See `docs/development/blind-listening.md`.
- Ships with a placeholder-audio generator from the G baseline. The browser UI itself is untested beyond a syntax check.

## render the Marinas score with the latest class presets

`v0.32.0` · 2026-12-19 · Feature

## render composed multi-part MIDI as full pieces with the best presets

`v0.31.0` · 2026-12-19 · Feature

## StoneAge town grammar range

`v0.30.0` · 2026-12-18 · Feature

- Town scene tempo, mode weights and progressions now cover the eleven other town tracks (slower, more minor, more held-tonic loops).
- `tools/midi_to_transcript.py` converts part A transcript MIDI for `tools/analyze_composition.py`. Results for these tracks are low confidence.

## Scene voices

`v0.29.0` · 2026-12-18 · Feature

- `perform.py --scene town|battle|dungeon --seed N out.wav` composes a piece and renders it with lead, accompaniment, bass and drum voices built from the instrument recipes (`scene_voices.py`, `voices/<scene>-<role>.vced`).

## StoneAge field grammar

`v0.28.0` · 2026-12-18 · Feature

- `profiles/stoneage-grammar.json` gains a `field` scene (ostinato bass, arpeggio accompaniment, light drums) read from the field tracks.
- Dungeon tempo and tonics were adjusted from sabgm_d2. Field f0 and the other town tracks are still not analysed.

## Performance layers

`v0.27.1` · 2026-12-18 · Fix

- Composer output now maps its accompaniment track to the pad voice instead of a second bass.

## StoneAge composition grammar

`v0.27.0` · 2026-12-18 · Feature

- `tools/transcribe_stems.py` and `tools/analyze_composition.py` read the town and battle loops like a musician: mode, one-chord-per-bar progressions, bass cells, lead contour, drum bars and form.
- `profiles/stoneage-grammar.json` holds the abstract rules (weights and rhythm cells, no melodies) for the composer, with town, battle and dungeon scenes.
- Findings are in `docs/research/stoneage-composition-analysis.md`. Other battle and dungeon tracks are low confidence.

## Composer module

`v0.26.0` · 2026-12-18 · Feature

- `composer.py` composes a 16 to 32 bar piece (form, motifs and their development, chords, bass, accompaniment, lead, drums) from a grammar JSON and writes a MIDI file with one channel per layer. `--seed` makes it reproducible.
- `--reference` checks the piece against reference MIDI (no 4 bar melodic or rhythmic match, n-gram overlap under a threshold) and retries with a new derived seed.
- The grammar format is in `docs/technical/composer-grammar.md`; the stone age grammar profile is not part of this change.

## Perform composed MIDI

`v0.25.0` · 2026-12-18 · Feature

- `perform.py song.mid out.wav` renders each MIDI channel with its own 155-byte FM voice through the Mac emulator, headless. `--hardware` sends only the lead layer to the FM1.

## unfreeze the flute timbre, keep flute-F baseline and add flute A/B

`v0.24.0` · 2026-12-19 · Feature

## Clearer night status

`v0.23.1` · 2026-12-19 · Fix

- `night status` now says "fixed preset, frozen timbre: not an error" for the flute classes, which have no free parameters.

## Marinas G ablations and lab doc

`v0.23.0` · 2026-12-19 · Feature

- `tools/marinas/g_run.py` runs resumable per-group ablations and an all-groups search with a fixed seed and held-out bars; `g_demo.py` renders stems and a new melody; `docs/technical/marinas-lab.md` records the F/G table.
- Gains over F are small (train 0.293 to 0.286); the all-groups search stopped at its 400-evaluation cap.

## Marinas overnight driver

`v0.22.0` · 2026-12-19 · Feature

- `python -m tools.marinas.night run|status` runs the whole pipeline unattended and writes a LISTEN index (see docs/technical/marinas-lab.md).
- Other tracks use a rough automatic transcription, so their class presets are exploratory.

## Marinas fit: inner gain fit, outer search, resumable rounds

`v0.21.0` · 2026-12-19 · Feature

- `tools/marinas/fit.py` adds F's gain fit as `InnerFit` (cached STFTs, unconfirmed notes down-weighted), `MultiInner` for shared timbres over several excerpts, and seeded, resumable `fit_round(state, inner, seed, budget_s)` returning top-K candidates.
- The G ablation runner and report are not in this commit.

## Marinas core: score, timbre params, renderer, registry

`v0.20.0` · 2026-12-19 · Feature

- `tools/marinas/` gains Note/Score events, bounded physical TimbreParams, a Performance model, an instrument registry and a stateless `render(score, params, perf, seed)` with per-component caching.
- Marinas F's arrangement is ported as `marinas_score()`; G fitting is not in this commit.

## Marinas F/G blind comparison page

`v0.19.0` · 2026-12-19 · Feature

- `python -m tools.marinas.ab_marinas` builds a blind equal-loudness page from candidate renders and a reference, with the key and six-axis scores in separate files.

## Marinas overnight runner

`v0.18.0` · 2026-12-19 · Feature

- `python -m tools.marinas.runner` runs checkpointed per-track and per-class fit jobs; reruns resume (see docs/technical/marinas-lab.md).
- Clustering and shared-instrument ranking are in `tools/marinas/cluster.py`. The real fit job waits for the core and metrics modules.

## Marinas scoring and blind listening sets

`v0.17.0` · 2026-12-19 · Feature

- `tools/marinas` scores a render on six separate axes and builds level-matched blind A/B pages with a separate key file.
- Marinas F/G comparison pages are still to come.

## Marinas excerpt selector

`v0.16.0` · 2026-12-19 · Feature

- `python -m tools.marinas.excerpts` lists the cleanest isolated excerpts per instrument class across all tracks (see docs/technical/marinas-lab.md).
- The overnight runner and clustering are not in yet.

## Play model-generated MIDI

`v0.15.0` · 2026-12-18 · Feature

- `engine.py --style model --midi FILE` loops a MIDI file written by a symbolic music model on the FM1, limited to three voices.
- `tools/amt_generate.py` and `tools/check_originality.py` are prototypes; generated material and the quality write-up are still pending.

## StoneAge instrument analysis

`v0.14.0` · 2026-12-18 · Feature

- New `tools/analyze_instruments.py`, `beats_beat_this.py` and `build_instrument_profile.py` tag instruments per Demucs stem and measure timbre; results in `profiles/stoneage-instruments.json` and `docs/research/stoneage-instruments.md`.
- Recipe hints are rule-based and unlistened; all 26 tracks are covered; Demucs stems leak, so treat tags as hints.

## Render MIDI through the emulator

`v0.13.0` · 2026-12-18 · Feature

- `emu.render_midi(path, voices)` and `emu.render_events(events, voices)` play a MIDI file or an event stream with one voice per channel. See `docs/technical/mac-emulator.md`.
- Only notes are read; controllers, bend and program changes are ignored.

## Repeatable emulator renders

`v0.12.1` · 2026-12-18 · Fix

- The emulator no longer reads uninitialised feedback memory, so rendering the same notes twice gives identical audio.

## Voice files on both backends

`v0.12.0` · 2026-12-18 · Feature

- `engine.py --voice-file voices/bass.vced` sends a 155-byte voice to the FM1 RAM, or uses it for every part with `--backend mac`.
- Mac EVE now plays the same seeded organ variant as the FM1. StoneAge split roles also work with the new track phrases.

## Offline DX7 renderer

`v0.11.0` · 2026-12-18 · Feature

- `emu.py` renders FM1 155-byte voices to stereo float audio, several parts at once, with `emu.write_wav` and `emu.play`. The Apache-2.0 msfa core is vendored in `third_party/msfa/` and compiled on first use.
- `test_emu.py` checks pitch, output level steps, envelope shape and the E.PIANO 1 and organ voices. No hardware recording was compared; FM1 filter, reverb and delay are not modelled. See `docs/research/mac-emulator-engines.md`.

## Mac emulator backend

`v0.10.0` · 2026-12-18 · Feature

- `engine.py --backend mac` renders bass, lead and pad on separate voices offline, then plays them or writes `--wav`. See `docs/technical/mac-emulator.md`.
- Voice files in `voices/` are shared 155-byte VCED files; three are placeholders. The FM1 still plays one voice at a time.

## EVE plays the organ voice

`v0.9.0` · 2026-12-18 · Feature

- `--style eve` loads the organ voice (155 RAM writes, one second wait) before playing and restores program 1 then 0 on exit. `--eve-program current` skips the load.
- Chords are slower and sparser, with swells from velocity and layered attacks. The seed picks one of three unheard organ variants.

## New StoneAge village and battle loops

`v0.8.0` · 2026-12-18 · Feature

- Town builds from sparse calls at 100 BPM. Battle drives a low pulse at 160 BPM. Both generate original lines from per-track statistics.
- Preset and filter choices are pending hardware verification.

## Complete RAM organ voice

`v0.7.1` · 2026-12-18 · Fix

- Load the entire voice with individual parameter changes, wait one second and play one three-second chord.
- The FM1 panel envelope setting may still affect the sound.

## Temporary FM1 drawbar organ

`v0.7.0` · 2026-12-18 · Feature

- Run `uv run python -m tools.fm1_organ` to hear a sustained organ chord and return to program 0.
- Compare two registrations or isolate program 0 operators. Exact envelope timing remains unverified.

## StoneAge statistics across six scenes

`v0.6.0` · 2026-12-18 · Feature

- Compare all 26 mixes in profiles/stoneage.json, including spread, rhythm, pitch and harmony estimates. Existing playback settings stay unchanged.
- Lead, bass and phrase estimates come from mixed audio and remain approximate.

## EVE ambient style

`v0.5.0` · 2026-12-18 · Feature

- Play slow sustained chords, swelling bass pulses and sparse bright replies with `--style eve`.
- Use `--eve-program current` for an organ voice already loaded in RAM. Hardware audition is pending.

## Four original game music scenes

`v0.4.0` · 2026-12-18 · Feature

- Choose town, field, battle or dungeon with `--style stoneage --scene town`. Space remains the default.
- Each scene uses one factory sound. Hardware listening is still pending.

## StoneAge style analysis

`v0.3.0` · 2026-12-18 · Feature

- Compare four scene types in profiles/stoneage.json or analyze local mixes with tools/analyze_style.py.
- The engine still plays its existing ambient style.

## Fuller, steadier ambient playback

`v0.2.1` · 2026-12-18 · Fix

- Keep the pad overlapping through the end and limit playback to four simultaneous notes.
- Narrow note velocities and smooth filter changes. Listening on the FM1 is still pending.

## Ambient engine preview

`v0.2.0` · 2026-12-18 · Feature

- Play a slow, evolving soundscape with `uv run engine.py` or preview its MIDI schedule offline with `--dry-run`.
- Set the duration with `--secs` and repeat a piece with `--seed`. Live playback still needs a listening check on the FM1.

## Play and monitor the FM1 from the terminal

`v0.1.0` · 2026-12-18 · Feature

- Run `uv run fm1.py` with list, listen, note, chord, pc, cc or send to inspect ports and control a connected FM1.
- Capture timestamped MIDI traffic in `logs/midi.jsonl`. Known firmware and bulk transfers are blocked.
