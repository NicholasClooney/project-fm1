"""Offline DX7 renderer for FM1 voices, built on the msfa core (Apache-2.0).

    voice = emu.load_voice("voice.syx")            # bytes(155)
    audio = emu.render([dict(voice=voice, channel=0,
                             events=[(0.0, "on", 60, 100), (1.0, "off", 60, 0)])],
                       seconds=3)                  # float32 (n, 2)
    emu.write_wav(audio, "out.wav"); emu.play(audio)

The C++ core is vendored in third_party/msfa and compiled on first use into
build/ (needs the Xcode command line tools, nothing else).
"""
import ctypes
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "third_party" / "msfa"
LIBRARY = ROOT / "build" / "libfm1emu.dylib"
BLOCK = 64  # msfa renders in blocks of 64 samples; events snap to a block start
VOICE_SIZE = 155

_lib = None


def _load_library():
    global _lib
    if _lib is None:
        newest = max(p.stat().st_mtime for p in SOURCE.iterdir())
        if not LIBRARY.exists() or LIBRARY.stat().st_mtime < newest:
            LIBRARY.parent.mkdir(exist_ok=True)
            subprocess.run([str(SOURCE / "build.sh"), str(LIBRARY)], check=True)
        lib = ctypes.CDLL(str(LIBRARY))
        lib.fm1_init.argtypes = [ctypes.c_double]
        lib.fm1_part_new.argtypes = [ctypes.c_char_p]
        lib.fm1_part_new.restype = ctypes.c_void_p
        lib.fm1_part_free.argtypes = [ctypes.c_void_p]
        lib.fm1_note_on.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
        lib.fm1_note_off.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.fm1_render.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                   ctypes.POINTER(ctypes.c_float)]
        _lib = lib
    return _lib


def _from_bytes(data):
    data = bytes(data)
    if len(data) == VOICE_SIZE:
        return data
    # Single voice dump: F0 43 0n 00 01 1B <155> <checksum> F7.
    if len(data) == 163 and data[:6] == bytes((0xF0, 0x43, data[2], 0, 1, 0x1B)) \
            and data[2] & 0xF0 == 0 and data[-1] == 0xF7:
        body = data[6:161]
        if (-sum(body)) & 0x7F != data[161]:
            raise ValueError("voice dump checksum mismatch")
        return body
    raise ValueError(f"expected 155 voice bytes or a 163 byte voice dump, got {len(data)}")


def load_voice(path_or_bytes):
    """A 155 byte VCED voice from raw bytes, a raw file, or a single voice .syx."""
    if isinstance(path_or_bytes, (bytes, bytearray, memoryview)):
        return _from_bytes(path_or_bytes)
    return _from_bytes(Path(path_or_bytes).read_bytes())


def voice_from_edits(messages):
    """Build a voice from FM1 parameter writes (F0 43 10 hi lo val F7).

    Covers voices the tools define as edits, e.g. the organ in organ.py,
    which writes all 155 bytes. Unwritten bytes stay 0.
    """
    voice = bytearray(VOICE_SIZE)
    for message in messages:
        message = bytes(message)
        if len(message) != 7 or message[:3] != b"\xf0\x43\x10" or message[-1] != 0xF7:
            raise ValueError(f"not a parameter write: {message.hex()}")
        voice[message[3] * 128 + message[4]] = message[5]
    return bytes(voice)


def render(parts, seconds, sr=44100):
    """Mix parts into float32 (n, 2). Each part is its own voice with 16 notes.

    parts: dicts with voice (155 bytes), channel (0-15, kept for the caller,
    parts are separate synths whatever the channel) and events
    [(t_seconds, "on"|"off", note, velocity)]. Events snap down to a 64 sample
    block (1.5 ms at 44.1 kHz). Output is mono duplicated to both channels,
    peaks stay inside +-1 but several loud parts can sum past it: clip is left
    to the caller.
    """
    lib = _load_library()
    lib.fm1_init(float(sr))
    total = int(round(seconds * sr))
    blocks = -(-total // BLOCK)
    mix = np.zeros(blocks * BLOCK, dtype=np.float32)
    for part in parts:
        voice = _from_bytes(part["voice"])
        handle = lib.fm1_part_new(voice)
        try:
            events = sorted(part.get("events", ()), key=lambda e: e[0])
            out = np.zeros(blocks * BLOCK, dtype=np.float32)
            pending = iter(events)
            event = next(pending, None)
            for block in range(blocks):
                while event is not None and int(event[0] * sr) < (block + 1) * BLOCK:
                    _, kind, note, velocity = event
                    if kind == "on" and velocity > 0:
                        lib.fm1_note_on(handle, int(note), int(velocity))
                    elif kind in ("on", "off"):
                        lib.fm1_note_off(handle, int(note))
                    else:
                        raise ValueError(f"unknown event {kind!r}")
                    event = next(pending, None)
                chunk = out[block * BLOCK:(block + 1) * BLOCK]
                lib.fm1_render(handle, BLOCK,
                               chunk.ctypes.data_as(ctypes.POINTER(ctypes.c_float)))
            mix += out
        finally:
            lib.fm1_part_free(handle)
    mix = mix[:total]
    return np.stack([mix, mix], axis=1)


def render_events(events, voices, seconds=None, sr=44100, default=None):
    """Render a stream of (t_seconds, channel, "on"|"off", note, velocity).

    voices maps MIDI channel (0-15) to a voice (155 bytes, or a path). Channels
    missing from voices use default, or are skipped when there is none.
    seconds defaults to the last event plus a 2 s release tail.
    """
    events = list(events)
    if seconds is None:
        seconds = max((e[0] for e in events), default=0) + 2.0
    by_channel = {}
    for t, channel, kind, note, velocity in events:
        voice = voices.get(channel, default)
        if voice is not None:
            by_channel.setdefault(channel, []).append((t, kind, note, velocity))
    parts = [dict(voice=_voice(voices.get(channel, default)), channel=channel,
                  events=items) for channel, items in sorted(by_channel.items())]
    return render(parts, seconds, sr)


def midi_events(path):
    """(t_seconds, channel, "on"|"off", note, velocity) from a .mid file.

    Tempo changes are honoured. Only notes are read; CC, bend and program
    changes are ignored.
    """
    import mido
    now = 0.0
    events = []
    for message in mido.MidiFile(str(path)):
        now += message.time
        if message.type == "note_on" and message.velocity > 0:
            events.append((now, message.channel, "on", message.note, message.velocity))
        elif message.type in ("note_on", "note_off"):
            events.append((now, message.channel, "off", message.note, 0))
    return events


def render_midi(path, voices, seconds=None, sr=44100, default=None):
    """Render a .mid file, one part per channel; see render_events."""
    return render_events(midi_events(path), voices, seconds, sr, default)


def _voice(value):
    return load_voice(value)


def write_wav(audio, path, sr=44100):
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as f:
        f.setnchannels(pcm.shape[1])
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes(pcm.tobytes())


def play(audio, sr=44100):
    """Play through afplay on a temp wav, blocking until it ends."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "emu.wav"
        write_wav(audio, path, sr)
        subprocess.run(["afplay", str(path)], check=True)
