"""Read the sample pool of a SoundFont (SF2, or SF3 with Ogg Vorbis samples).

Only what the t1 sample drum kit needs: every sample as mono float with its
rate, and which drum kit presets use it. The file is treated as untrusted
data: fixed-size records, every offset checked against the buffer.
See docs/research/t1-sample-drums.md.
"""
import hashlib
import io
import struct

import numpy as np
import soundfile as sf

DRUM_BANK = 128  # SoundFont bank number of percussion presets
GEN_INSTRUMENT, GEN_KEYRANGE, GEN_SAMPLE = 41, 43, 53
SF3_COMPRESSED = 0x10  # sample type flag: start and end are byte offsets of an Ogg stream
ROM_SAMPLE = 0x8000


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _chunks(buf, start, end):
    """(id, body offset, size) of each RIFF chunk between start and end."""
    p = start
    while p + 8 <= end:
        size = struct.unpack_from("<I", buf, p + 4)[0]
        if p + 8 + size > end:
            break
        yield buf[p:p + 4], p + 8, size
        p += 8 + size + (size & 1)


def _text(raw):
    return raw.split(b"\0")[0].decode("latin1", "replace")


def read(path):
    """Samples of a SoundFont.

    Returns a list of dicts: name, sr, data (mono float64, or None when it
    cannot be decoded) and uses, the drum kit zones that play the sample as
    "kit <program> <preset>, key <lo>-<hi>".
    """
    buf = open(path, "rb").read()
    if buf[:4] != b"RIFF" or buf[8:12] != b"sfbk":
        raise ValueError("%s is not a SoundFont" % path)
    smpl, pdta = None, {}
    for cid, body, size in _chunks(buf, 12, len(buf)):
        if cid != b"LIST":
            continue
        kind = buf[body:body + 4]
        for c2, b2, s2 in _chunks(buf, body + 4, body + size):
            if kind == b"sdta" and c2 == b"smpl":
                smpl = (b2, s2)
            elif kind == b"pdta":
                pdta[c2] = (b2, s2)
    if smpl is None:
        raise ValueError("%s has no sample data" % path)

    def records(cid, fmt):
        body, size = pdta[cid]
        n = struct.calcsize(fmt)
        return [struct.unpack_from(fmt, buf, body + i * n) for i in range(size // n)]

    samples = []
    for name, start, end, _, _, sr, _, _, _, kind in records(b"shdr", "<20sIIIIIBbHH")[:-1]:
        data = None
        if kind & SF3_COMPRESSED:
            if start < end <= smpl[1]:
                try:
                    data, sr = sf.read(io.BytesIO(buf[smpl[0] + start:smpl[0] + end]))
                    if data.ndim > 1:
                        data = data.mean(axis=1)
                except Exception:  # an undecodable sample is skipped, not fatal
                    data = None
        elif not kind & ROM_SAMPLE and start < end and end * 2 <= smpl[1]:
            data = np.frombuffer(buf, "<i2", end - start, smpl[0] + start * 2).astype(np.float64) / 32768
        samples.append(dict(name=_text(name), sr=sr, data=data, uses=[]))

    inst, ibag, igen = records(b"inst", "<20sH"), records(b"ibag", "<HH"), records(b"igen", "<HH")
    phdr, pbag, pgen = records(b"phdr", "<20sHHHIII"), records(b"pbag", "<HH"), records(b"pgen", "<HH")
    zones = {}  # instrument index -> list of (sample index, key lo, key hi)
    for i in range(len(inst) - 1):
        zones[i] = []
        for z in range(inst[i][1], min(inst[i + 1][1], len(ibag) - 1)):
            gens = dict(igen[ibag[z][0]:ibag[z + 1][0]])
            if GEN_SAMPLE in gens and gens[GEN_SAMPLE] < len(samples):
                keys = gens.get(GEN_KEYRANGE, 0x7F00)
                zones[i].append((gens[GEN_SAMPLE], keys & 255, keys >> 8))
    for p in range(len(phdr) - 1):
        name, program, bank = _text(phdr[p][0]), phdr[p][1], phdr[p][2]
        if bank != DRUM_BANK:
            continue
        for z in range(phdr[p][3], min(phdr[p + 1][3], len(pbag) - 1)):
            gens = dict(pgen[pbag[z][0]:pbag[z + 1][0]])
            for index, lo, hi in zones.get(gens.get(GEN_INSTRUMENT), []):
                use = "kit %d %s, key %d-%d" % (program, name, lo, hi)
                if use not in samples[index]["uses"]:
                    samples[index]["uses"].append(use)
    return samples
