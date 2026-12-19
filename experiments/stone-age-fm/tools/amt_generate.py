"""Continue a transcribed MIDI prompt with the Anticipatory Music Transformer (needs the m22 venv)."""
import argparse
from pathlib import Path
import time

import mido
import torch
from anticipation.convert import events_to_midi, midi_to_events
from anticipation.sample import generate
from anticipation.vocab import MIDI_TIME_OFFSET, TIME_RESOLUTION
from transformers import AutoModelForCausalLM

MODEL = "stanford-crfm/music-medium-800k"


def merge(paths_programs, out):
    """Merge single-track MIDI files into one file with the given programs."""
    merged = mido.MidiFile(ticks_per_beat=480)
    for i, (path, program) in enumerate(paths_programs):
        track = mido.MidiTrack([mido.Message("program_change", program=program, channel=i)])
        for msg in mido.merge_tracks(mido.MidiFile(path).tracks):
            if msg.type in ("note_on", "note_off"):
                track.append(msg.copy(channel=i))
            elif msg.type == "set_tempo" and i == 0:
                merged.tracks.append(mido.MidiTrack([msg]))
        merged.tracks.append(track)
    merged.save(out)


def run(prompt, out, prompt_secs, total_secs, seed):
    torch.manual_seed(seed)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    model = AutoModelForCausalLM.from_pretrained(MODEL).to(device)
    events = midi_to_events(prompt)
    start = time.time()
    # Keep prompt events up to prompt_secs; trim the rest.
    head = []
    for i in range(0, len(events), 3):
        if events[i] - MIDI_TIME_OFFSET >= prompt_secs * TIME_RESOLUTION:
            break
        head.extend(events[i:i+3])
    head = head[-3 * 600:]  # the context window is limited; keep the newest notes
    result = generate(model, prompt_secs, total_secs, inputs=head, top_p=0.98)
    mid = events_to_midi(result)
    mid.save(out)
    print(f"generated {out} in {time.time()-start:.0f}s on {device}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("prompt"); p.add_argument("out")
    p.add_argument("--prompt-secs", type=float, default=12)
    p.add_argument("--total-secs", type=float, default=45)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    run(a.prompt, a.out, a.prompt_secs, a.total_secs, a.seed)
