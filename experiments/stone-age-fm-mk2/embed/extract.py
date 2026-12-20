"""Embed every rated wav with CLAP or MERT and cache the vectors. Run inside the embed venv, offline:

    HF_HUB_OFFLINE=1 scratch/tools/embed-venv/bin/python -m embed.extract {clap,mert} [--rounds scratch/embed/rounds.json]

Cache: scratch/embed/vectors/<model>/<stem>-<sha1 of path>.npy
  clap: (512,) audio embedding, L2-normalised by the model head.
  mert: (13, T, 768) float16, the 13 hidden states (encoder input plus 12 transformer layers), ~75 frames per second.
Models load from scratch/tools/embed-models (see embed/convert_weights.py); MERT code is the local copy, never the hub.
"""
import argparse
import hashlib
from pathlib import Path

import numpy as np

from embed.audio import load_mono
from embed.items import load_items, unique_wavs

MODELS = Path("scratch/tools/embed-models")
VECTORS = Path("scratch/embed/vectors")


def vector_path(model, wav):
    h = hashlib.sha1(str(Path(wav).resolve()).encode()).hexdigest()[:10]
    return VECTORS / model / f"{Path(wav).stem}-{h}.npy"


def clap_embedder():
    import torch
    from transformers import ClapModel, ClapProcessor
    proc = ClapProcessor.from_pretrained(str(MODELS / "clap"), local_files_only=True)
    model = ClapModel.from_pretrained(str(MODELS / "clap"), local_files_only=True).eval()
    sr = proc.feature_extractor.sampling_rate

    def embed(wav):
        x = load_mono(wav, sr)
        inputs = proc(audio=[x], sampling_rate=sr, return_tensors="pt")
        with torch.no_grad():
            e = model.get_audio_features(**inputs)
        e = getattr(e, "pooler_output", e)
        return e[0].numpy().astype(np.float32)
    return embed


def mert_embedder():
    import torch
    from transformers import AutoModel, Wav2Vec2FeatureExtractor
    path = str(MODELS / "mert")
    proc = Wav2Vec2FeatureExtractor.from_pretrained(path, local_files_only=True)
    model = AutoModel.from_pretrained(path, trust_remote_code=True, local_files_only=True).eval()
    sr = proc.sampling_rate

    # transformers 5 collects hidden states with decorators that MERT's own forward lacks, so hook the encoder:
    # the input of layer 0 (output of the encoder dropout) and the output of each of the 12 layers.
    taken = []
    first = lambda mod, args, out: taken.append(out)
    take = lambda mod, args, out: taken.append(out[0] if isinstance(out, tuple) else out)
    model.encoder.dropout.register_forward_hook(first)
    for layer in model.encoder.layers:
        layer.register_forward_hook(take)

    def embed(wav):
        x = load_mono(wav, sr)
        inputs = proc(x, sampling_rate=sr, return_tensors="pt")
        taken.clear()
        with torch.no_grad():
            model(**inputs)
        return torch.stack(taken)[:, 0].numpy().astype(np.float16)
    return embed


EMBEDDERS = {"clap": clap_embedder, "mert": mert_embedder}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model", choices=sorted(EMBEDDERS))
    ap.add_argument("--rounds", default="scratch/embed/rounds.json")
    a = ap.parse_args(argv)
    wavs = unique_wavs(load_items(a.rounds))
    todo = [w for w in wavs if not vector_path(a.model, w).exists()]
    print(f"{a.model}: {len(wavs)} wavs, {len(todo)} to embed", flush=True)
    if not todo:
        return
    embed = EMBEDDERS[a.model]()
    for i, w in enumerate(todo, 1):
        out = vector_path(a.model, w)
        out.parent.mkdir(parents=True, exist_ok=True)
        np.save(out, embed(w))
        print(f"  {i}/{len(todo)} {w}", flush=True)


if __name__ == "__main__":
    main()
