"""Copy the pinned CLAP and MERT files out of the HF cache into plain local folders and convert the pickle
weights to safetensors, loading the pickle with weights_only=True. Run once in the embed venv, offline.

    HF_HUB_OFFLINE=1 HF_HOME=scratch/tools/hf scratch/tools/embed-venv/bin/python -I embed/convert_weights.py

Output: scratch/tools/embed-models/{clap,mert}/ (model.safetensors, config and, for MERT, the two code files
that were read in full; load with trust_remote_code on that local folder, never on the hub id).
"""
import shutil
import sys
from pathlib import Path

import torch
from huggingface_hub import snapshot_download
from safetensors.torch import save_file

OUT = Path("scratch/tools/embed-models")
REPOS = {
    "clap": ("laion/larger_clap_music", "a0b4534a14f58e20944452dff00a22a06ce629d1"),
    "mert": ("m-a-p/MERT-v1-95M", "12af15fef9d0ac838c3f475bfbbf26d2060dd4f5"),
}


def convert(name):
    repo, rev = REPOS[name]
    src = Path(snapshot_download(repo, revision=rev, local_files_only=True))
    dst = OUT / name
    dst.mkdir(parents=True, exist_ok=True)
    for f in src.iterdir():
        if f.name == "pytorch_model.bin":
            continue
        shutil.copy2(f.resolve(), dst / f.name)
    state = torch.load(src / "pytorch_model.bin", map_location="cpu", weights_only=True)
    state = {k: v.contiguous().clone() for k, v in state.items()}
    save_file(state, str(dst / "model.safetensors"), metadata={"format": "pt"})
    print(name, len(state), "tensors ->", dst)


if __name__ == "__main__":
    for n in sys.argv[1:] or REPOS:
        convert(n)
