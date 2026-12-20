"""M40: one plain HTML page from the outputs of m40_compare, m40_midi_check and m40_gm_diff.

    python -m tools.m40_page [--dir scratch/m40]

Writes scratch/m40/out/index.html. Audio is linked, never embedded. Serve with:
    python -m http.server PORT --bind 127.0.0.1 --directory scratch/m40/out   and   ts-serve PORT
"""
import argparse
import html
import json
from pathlib import Path

from candidates import build as b

NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def pname(k):
    return f"{k} {NAMES[k % 12]}{k // 12 - 1}"


def pads():
    d = b.MK2 / "scratch" / "samgir-agent" / "V7" / "Pads"
    return {int(p.name.split("-")[0]): p.stem.split("-", 1)[1] for p in d.glob("*.wav")}


def audio(label, f, note=""):
    return f"<p><b>{label}</b> {note}<br><audio controls preload='none' src='{f}'></audio> <a href='{f}'>{f}</a></p>"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, default=b.MK2 / "scratch" / "m40")
    a = ap.parse_args()
    info = json.loads((a.dir / "out" / "info.json").read_text())
    chk = json.loads((a.dir / "midi_check.json").read_text())
    gm = json.loads((a.dir / "gm_diff.json").read_text())
    pd = pads()
    rm = info["rms"]
    dp = info["dry_params"]
    notes = chk["notes"]
    flagged = [n for n in notes if n["flags"]]
    h = ["<meta charset=utf-8><meta name=viewport content='width=device-width'><title>M40 t0 A/B/C/D</title>",
         "<style>body{font:15px sans-serif;max-width:1100px;margin:1em auto;padding:0 1em}audio{width:100%;max-width:560px}"
         "table{border-collapse:collapse;font-size:13px}td,th{border:1px solid #bbb;padding:3px 6px;vertical-align:top}"
         "tr.f td{background:#fff3b0}td.ev{max-width:420px;font-size:12px}th{background:#eee}code{background:#eee}</style>",
         "<h1>t0 window: original vs Mix7 vs FM Air vs FM Dry</h1>",
         "<p>Window: t0 sample 647868 (29.38177 s) at 22050 Hz, first 4.897 s (8 beats, 98 BPM). Window start confirmed by "
         "cross-correlation with Mix7 (offset 0 samples within +-2 s of the old start). Numbers only; nobody has listened yet.</p>",
         "<h2>1. The 20 s file</h2>", audio("ABCD_20s.wav", "ABCD_20s.wav"),
         "<table><tr><th>time</th><th>version</th><th>what it is</th></tr>"
         f"<tr><td>00:00</td><td>A</td><td>original t0, gain x{info['gain_A_to_B_rms']:.3f} so its stereo RMS equals B</td></tr>"
         "<tr><td>00:05</td><td>B</td><td>Mix7.wav as is (Air + Dry + Hands + Low stems, no extra gain)</td></tr>"
         "<tr><td>00:10</td><td>C</td><td>B with only Air replaced</td></tr>"
         "<tr><td>00:15</td><td>D</td><td>B with only Dry replaced</td></tr></table>"
         f"<p>Each slot is 5 s, the 4.897 s window plus silence. Output 44.1 kHz stereo 16 bit; common gain {info['common_gain']:.2f}; "
         f"peaks A {info['peaks']['A']:.2f}, B {info['peaks']['B']:.2f}, C {info['peaks']['C']:.2f}, D {info['peaks']['D']:.2f} (no clipping).</p>",
         "<h3>What changed in C (Air)</h3><ul>"
         "<li>Only the Air stem (sample-based Blend, 25 notes) is replaced; Dry, Hands, Low, all MIDI onsets, velocities and the mix gain are untouched.</li>"
         "<li>New Air: emu FM render of the c11 voice (<code>organ-darker</code>, six additive carriers, harmonics x0.5 1 1 2 3 4), same 25 V7 Air notes, "
         "note length x1.5 (c11 setting), dry first, then the r4-08 hall (rt60 2.5 s, wet 0.9, width 0.5, centre pan).</li>"
         f"<li>Level: each channel scaled to the old Air stem's RMS (L {rm['air_solo_mix7'][0]:.4f}, R {rm['air_solo_mix7'][1]:.4f}). "
         "Not changed: pitch, onset, MIDI velocity value. Not controlled: the emu velocity curve differs from the Mix7 renderer's (v/127)^2, so loudness between notes may differ.</li></ul>",
         "<h3>What changed in D (Dry)</h3><ul>"
         "<li>Only the Dry stem (sample-based, 109 notes in the whole MIDI) is replaced; Air, Hands, Low untouched.</li>"
         f"<li>New Dry: the M30 dry-voice fit used on the 8050 page (<code>scratch/axes/dryfit2.jsonl</code>, best train row: train {info['dry_fit_train']:.2f} dB, "
         f"held-out {info['dry_fit_valid']:.2f} dB; note length x{dp['air_dur']}, sustain {dp['sustain']}, decay rate {dp['decay_rate']}, release {dp['release']}), "
         "on the same V7 Dry notes, no reverb.</li>"
         f"<li>Level and pan: each channel scaled to the old Dry stem's RMS (L {rm['dry_solo_mix7'][0]:.4f}, R {rm['dry_solo_mix7'][1]:.4f}), so the left lean is kept as a level ratio, "
         "not as a spectral pan. Same velocity caveat as C.</li></ul>",
         "<h2>2. Separate files</h2><h3>Whole mix</h3>",
         audio("A original", "A_original.wav"), audio("B Mix7", "B_mix7.wav"),
         audio("C Air replaced", "C_air_replaced.wav"), audio("D Dry replaced", "D_dry_replaced.wav"),
         "<h3>Air: solo / in mix / muted</h3>",
         audio("solo, Mix7 Air stem", "air_solo_mix7.wav"), audio("solo, FM Air (dry + hall)", "air_solo_fm.wav"),
         audio("solo, FM Air, dry only (before the hall; level not matched to the stem)", "air_solo_fm_dryonly.wav"),
         audio("in mix, old Air = B", "B_mix7.wav"), audio("in mix, FM Air = C", "C_air_replaced.wav"),
         audio("muted: Mix7 without Air", "air_muted_in_mix.wav"),
         "<h3>Dry: solo / in mix / muted</h3>",
         audio("solo, Mix7 Dry stem", "dry_solo_mix7.wav"), audio("solo, FM Dry", "dry_solo_fm.wav"),
         audio("in mix, old Dry = B", "B_mix7.wav"), audio("in mix, FM Dry = D", "D_dry_replaced.wav"),
         audio("muted: Mix7 without Dry", "dry_muted_in_mix.wav"),
         "<h2>3. B vs old GM (Samgir.wav, the rejected control), numbers on the same window</h2>",
         "<p>All rows are proxies measured on the audio against the original (original = 1.0 or 0 by definition). GM is mono and starts "
         f"{gm['gm_lag_samples']} samples ({gm['gm_lag_samples'] / 22.05:.0f} ms) off by cross-correlation; not compensated. They say where the two differ, not which sounds better.</p>"
         "<table><tr><th>item</th><th>metric</th><th>original</th><th>B Mix7</th><th>GM</th></tr>"]
    rows = [("drums", "low-band onsets (<200 Hz)", "drums_low_onsets"), ("drums", "low-band onset F1 vs original (40 ms)", "drums_low_F1"),
            ("drums", "high-band onsets (>2 kHz)", "drums_high_onsets"), ("drums", "high-band onset F1 vs original", "drums_high_F1"),
            ("retriggers", "onset pairs <60 ms apart, low", "retrigger_pairs_low"), ("retriggers", "onset pairs <60 ms apart, high", "retrigger_pairs_high"),
            ("bass pitch", "frames within 50 cents of original f0", "bass_f0_within_50c"), ("bass pitch", "same, octave-folded", "bass_f0_within_50c_octave_folded"),
            ("bass pitch", "median f0 (Hz)", "bass_f0_median_hz"), ("wrong notes", "per-beat chroma cosine (200-2000 Hz), mean", "chroma_cos_mean"),
            ("wrong notes", "per-beat chroma cosine, beats 1-7", "chroma_cos_per_beat"), ("dynamics", "50 ms envelope correlation (dB)", "envelope_corr_dB"),
            ("dynamics", "loudness range p95-p10 (dB)", "loudness_range_dB_p95_p10"), ("durations", "median time to fall 10 dB, 200-2000 Hz (s)", "fall10dB_mid_s"),
            ("space", "median time to fall 20 dB, >1 kHz (s)", "fall20dB_high_s"), ("pan", "side/mid (dB)", "side_over_mid_dB"), ("pan", "L/R RMS (dB)", "LR_rms_dB")]
    for item, label, key in rows:
        h.append(f"<tr><td>{item}</td><td>{label}</td>" + "".join(f"<td>{html.escape(str(gm[n][key]))}</td>" for n in ("original", "B_mix7", "GM_samgir")) + "</tr>")
    h.append("</table>")
    cnt = {}
    for n in flagged:
        for f in n["flags"]:
            cnt[f] = cnt.get(f, 0) + 1
    h += ["<h2>4. MIDI check: Air and Dry, per beat</h2>",
          f"<p><b>{len(flagged)} of {len(notes)} notes flagged</b> ({', '.join(f'{k} {v}' for k, v in sorted(cnt.items()))}; a note can carry several). "
          "Nothing deleted, nothing quantised: onsets are the raw ticks of Mix7.mid (960 per beat). Highlighted rows are flagged. "
          "Confidence = mean of onset score and pitch score minus 0.15 per flag, a ranking aid, not a probability.</p>",
          "<ul><li><b>octave-pair</b>: a +-12 partner sounds at the same onset in the MIDI (Dry 53/65, 55/67 type).</li>"
          "<li><b>octave-ambiguous</b>: the original has more energy at f0/2 or 2*f0 than at f0 in the note span.</li>"
          "<li><b>harmonic-note</b>: sits 12/19/24 semitones above a simultaneous lower note, so it may be that note's partial.</li>"
          "<li><b>weak-onset</b> / <b>weak-pitch</b>: no clear onset flux peak / f0 under 6 dB over the local spectral floor.</li>"
          "<li><b>tail-overlap</b>: the same pitch is struck again within 0.4 s while its tail is still within 12 dB.</li>"
          "<li><b>never-alone</b>: the pitch occurs in the whole MIDI only with an octave partner. A drum trigger within 30 ms is in the evidence column, not a flag (true for most onsets).</li></ul>",
          "<table><tr><th>layer</th><th>beat</th><th>onset s</th><th>dur s</th><th>vel</th><th>pitch</th><th>conf</th><th>flags</th><th>evidence</th></tr>"]
    for n in notes:
        h.append(f"<tr class='{'f' if n['flags'] else ''}'><td>{n['layer']}</td><td>{n['beat']}+{n['beat_pos']:.2f}</td><td>{n['onset_s']}</td>"
                 f"<td>{n['dur_s']}</td><td>{n['vel']}</td><td>{pname(n['pitch'])}</td><td>{n['confidence']}</td>"
                 f"<td>{html.escape(', '.join(n['flags']))}</td><td class=ev>{html.escape(n['evidence'])}</td></tr>")
    h.append("</table><h3>Hands and Low are triggers, not pitches</h3>"
             "<p>The MIDI key of Hands (36-46) and Low (47-54) selects a pad sample cut from the recording, so it is a trigger slot, not a bass note. "
             "Low in particular is a low-frequency slice, not yet a bass line. Listed for timing only; not scored, not flagged.</p>"
             "<table><tr><th>layer</th><th>beat</th><th>onset s</th><th>key</th><th>pad sample</th><th>vel</th></tr>")
    for t in chk["triggers"]:
        h.append(f"<tr><td>{t['layer']}</td><td>{t['beat']}+{t['beat_pos']:.2f}</td><td>{t['onset_s']}</td><td>{t['key']}</td><td>{pd.get(t['key'], '?')}</td><td>{t['vel']}</td></tr>")
    h.append("</table><h2>Not verified</h2><ul><li>Nothing here was listened to; all checks are numeric.</li>"
             "<li>FM1 hardware not involved; renders use the emu FM emulator.</li>"
             "<li>Velocity-to-loudness curve differs between the emu and the Mix7 renderer.</li></ul>")
    (a.dir / "out" / "index.html").write_text("\n".join(h))
    print("flagged", len(flagged), "of", len(notes))


if __name__ == "__main__":
    main()
