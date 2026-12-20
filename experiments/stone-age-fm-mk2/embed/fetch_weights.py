"""Download the pinned CLAP and MERT files into HF_HOME and verify their sha256. Run once, inside the embed venv.

    HF_HOME=scratch/tools/hf scratch/tools/embed-venv/bin/python -I embed/fetch_weights.py

Only the listed files are fetched, at the pinned revisions. Later runs set HF_HUB_OFFLINE=1.
"""
import hashlib
import sys

from huggingface_hub import hf_hub_download

PINS = {
    ("laion/larger_clap_music", "a0b4534a14f58e20944452dff00a22a06ce629d1"): {
        "pytorch_model.bin": "5c289311f4a030d768af7ffbfdecd01b008aa64824211899a4e59f4f9d154fd1",
        "config.json": None, "preprocessor_config.json": None, "merges.txt": None, "vocab.json": None,
        "tokenizer.json": None, "tokenizer_config.json": None, "special_tokens_map.json": None,
    },
    ("m-a-p/MERT-v1-95M", "12af15fef9d0ac838c3f475bfbbf26d2060dd4f5"): {
        "pytorch_model.bin": "a2b8b747f72c06e0595aeae41ae5473f4364938c6b39b2c58be38c48e6bd3fcd",
        "config.json": None, "preprocessor_config.json": None,
        "configuration_MERT.py": None, "modeling_MERT.py": None,
    },
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    for (repo, rev), files in PINS.items():
        for name, want in files.items():
            path = hf_hub_download(repo, name, revision=rev)
            got = sha256(path)
            print(f"{repo} {name} {got}")
            if want and got != want:
                sys.exit(f"SHA256 MISMATCH {repo}/{name}: want {want}")


if __name__ == "__main__":
    main()
