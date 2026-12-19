# M23-1 source analysis: how the opening of `sabgm_t0` is built

Summary: the first hit is two layers, a fixed PCM-like percussive sound replayed at exactly the same speed, plus a separate bass tone (about 62 Hz, other notes 86 Hz). The percussive sound is panned right and recurs unchanged at several positions and in two other tracks. Instrument names (kick, tom, conga) stay hypotheses. Everything here is measured on `scratch/marinas-lab/bgm80/sabgm_t0.wav` (22.05 kHz, 8-bit, stereo); tools in `tools/m23_1/analysis/`, outputs in `scratch/m23-1-out/analysis/` (git-ignored).

## Answers to the six questions

1. **Repeated PCM samples?** Yes for the percussive layer (high confidence). Its part above 300 Hz matches at normalised cross-correlation 0.88 to 0.97 at 0.014, 1.855, 2.463, 4.304, 4.911, 6.753 and 7.361 s. The bass layer is separate and is not the same waveform each time.
2. **Same waveform with speed, gain or envelope change?** Speed: no. Searching the template over ratios 0.5 to 2.0 (41 steps) finds matches only at ratio 1.00; other ratios only match low-frequency bass notes, which is a false positive. Gain: yes, the replays at 4.911 and 7.361 are about 6 dB quieter in the click band than at 0.014 and 2.463 (high-band rms 0.036 and 0.032 against 0.073 and 0.077). Envelope: not measured separately; the replays share one shape.
3. **How many layers?** At the first hit, two: the percussive hit and a bass tone. Across the whole 9 s the 8-component NMF (`stems/sabgm_t0_nmf8_c*.wav`, `sabgm_t0_nmf8.json`) shows at least four roles: bass (components 1 and 3, peaks 65 and 86 Hz), a mid sustained layer (0, 2, 7), a 350 to 520 Hz percussive layer (5 and 6) and a 5 kHz-centroid layer that only starts after 5 s (4). These are hypotheses.
4. **Bass vs percussion bands?** The bass is below about 150 Hz (62 to 86 Hz, near-sine: second harmonic 20 to 32 dB down). The percussive hit has its energy in 300 Hz to 4 kHz: centroid 2.1 kHz with a 512-sample window, median 470 to 590 Hz, 90 % point 1.1 to 4.3 kHz depending on window length. Its onset is fast (rise about 6 ms) and the tail stays within 15 dB of peak for about 80 ms, so it is more than a click.
5. **Cleanest single hit?** The first hit at the start of the file: nothing sounds before 4 ms, so it has no earlier overlap. It still contains the bass tone. Files: `first_hit/hit1_raw_stereo_extracted.wav` (0 to 0.13 s), `hit1_sub_below300_separated.wav`, and for the percussive part alone `hit1_click_above300_avg_of_replays_extracted.wav` (mean of 7 aligned replays; the bass differs between replays so it averages out) plus `_median_` and `_firstcopy_` variants. Pairwise ncc between the aligned copies is 0.69 to 0.93.
6. **Cleaner copy in another track?** Same speed-1.00 match in `sabgm_f0` (0.93 at 27.09 s, weaker repeats) and `sabgm_t1` (0.88 at 17.09 s; 0.81 at 50.09, 54.88, 59.68 and 64.48 s, where little else plays). The `sabgm_t1` copies have no 62 Hz tone and the same right pan, but copies correlate only 0.69 to 0.85 with each other, so other layers are present. Saved as `first_hit/t1_hit_avg_of_replays_extracted.wav` and `t1_hit_first_copy_extracted.wav`. `sabgm_t1` is 16-bit, not 8-bit. No track gave a clearly cleaner copy than the averaged t0 replays; the other 23 tracks show no match above 0.8.

## Other facts

- Timeline: file starts silent; the bass starts at 4 ms (about 63 Hz, amplitude 6/128 rising), the percussive hit at about 16 ms. The next onset is at about 0.135 s (ncc 0.89 against the first window).
- Loop: whole-mix loop period about 2.4484 s (53 987 samples, jitter of ±20 samples when aligning on the low-frequency template); first hit recurs at 2.463 and 4.911 s. Successive loop passes differ because layers enter (mix ncc 0.87 at pass 1, lower later), so averaging whole loops does not isolate drums.
- Bass notes under the replays: 63 to 65 Hz at 0.014, 2.463, 4.911, 7.361 s and 86 Hz at 1.855, 4.304, 6.753 s (a ratio of about 4:3).
- Percussive click is panned right: L rms 0.029, R rms 0.076 (band above 300 Hz).

## Stems (all `separated`, mid channel, 9 s)

`scratch/m23-1-out/analysis/stems/sabgm_t0_`: `hpss_harmonic`, `hpss_percussive` (median filter, 31 by 31, soft masks), `band_below150`, `band_above150`, `nmf8_c0` to `nmf8_c7`.

## Caveats

- HPSS and NMF stems leak: HPSS puts the low bass attack into the percussive stem, so use the hit files above for the reference, not the stems.
- The mean over replays is 7 samples only, including some where other layers sit under the hit. A cleaner click estimate needs more replays (the full 71 s has more: `xcorr.py`) or a joint fit.
- Onset cross-correlation between different positions in the percussive stem peaks at 0.8 to 0.98, but the best pairs are loop copies 2.449 s apart, which prove the loop, not a shared sample. The shared-sample evidence comes from the above-300 Hz template at ratio 1.00 at positions that are not loop copies (0.014 and 1.855 s).
- Speed ratio for bass notes was not tested; the bass could be a pitched PCM or a synthesized sine.

## Listening set (part B)

`tools/m23_1/listen/` builds 17 RMS-matched, labelled WAVs and 11 plots into `../../scratch/m23-1-out/listen/`, indexed in `../../scratch/m23-1-out/LISTEN.md` (each file marked extracted, separated or synthesized, with its gain). Run `python -m tools.m23_1.listen.build` with the marinas venv, then `python -m tools.m23_1.listen.plots` with `../../scratch/m23-1-out/venv-plot` (matplotlib; not in the shared venv). Contents: original opening, percussion stems (HPSS, high-passed), bass stems (below 150 Hz, NMF 1+3), candidate voices (NMF 4, 5, 6 and the frozen G render, which is not time-aligned), the single hit (raw, percussive mean, bass part, each also repeated 4 times), the 7 replays in sequence (raw and above 300 Hz) and the residual.

What the plots show about the first hit: the bass band stays at one level for about 90 ms and then drops by 20 dB or more within 5 ms (a gated note, not a natural decay); the bands above 300 Hz start at 16 ms and fall 15 to 25 dB over the next 50 ms; the dominant low partial reads 62 to 65 Hz.

## Follow-ups

- Is the bass a pitched sample or a synthesized sine? Test the speed ratio of the bass note between the 62 and 86 Hz notes: a pitched sample keeps its waveform shape when resampled, a sine does not change shape at all. The 4:3 ratio and the stronger 3rd harmonic on the 86 Hz notes (h3 about -25 dB against -38 dB) hint at a shape change, which favours a sample or a non-sine oscillator.
- Envelope per replay of the percussive hit: fit amplitude against time for each of the 7 replays and check whether only the gain changes (the 4.911 and 7.361 s replays are about 6 dB lower) or the decay as well.
- The mean percussive hit uses 7 replays; the full 71 s has more usable ones.
