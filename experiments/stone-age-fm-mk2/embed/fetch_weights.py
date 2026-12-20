"""Download the pinned CLAP and MERT files into HF_HOME and verify their sha256. Run once, inside the embed venv.

    HF_HOME=scratch/tools/hf scratch/tools/embed-venv/bin/python -I embed/fetch_weights.py

Only the listed files are fetched, at the pinned revisions; every file has a pinned sha256 and a mismatch stops the run. Later runs set HF_HUB_OFFLINE=1.
"""
import hashlib
import sys

from huggingface_hub import hf_hub_download

PINS = {
    ("laion/larger_clap_music", "a0b4534a14f58e20944452dff00a22a06ce629d1"): {
        "pytorch_model.bin": "5c289311f4a030d768af7ffbfdecd01b008aa64824211899a4e59f4f9d154fd1",
        "config.json": "2d7722d338bb83ea8824272b1431f088954d3425d79eb3c2d39489478516dc03",
        "preprocessor_config.json": "9739f58296aa6f9ac18008fd0150fb2649bc554985fbde86d0a4041c882ac753",
        "merges.txt": "1ce1664773c50f3e0cc8842619a93edc4624525b728b188a9e0be33b7726adc5",
        "vocab.json": "ed19656ea1707df69134c4af35c8ceda2cc9860bf2c3495026153a133670ab5e",
        "tokenizer.json": "dc239041d98de27ffc3975473a1a23e3db4c937b23c138c38bbc66588bd247e5",
        "tokenizer_config.json": "e2eb445cfdbf4711de620cbdf10478b0423950799e85652d9f28da47066ab86d",
        "special_tokens_map.json": "06e405a36dfe4b9604f484f6a1e619af1a7f7d09e34a8555eb0b77b66318067f",
    },
    ("m-a-p/MERT-v1-95M", "12af15fef9d0ac838c3f475bfbbf26d2060dd4f5"): {
        "pytorch_model.bin": "a2b8b747f72c06e0595aeae41ae5473f4364938c6b39b2c58be38c48e6bd3fcd",
        "config.json": "ea2627c4c7825cd66f3c944b6b966331604c35928174e0100cd4a82829424e32",
        "preprocessor_config.json": "cc5a5e4a5d3b1a758a5ed984b2eaa15bb0522d811d44a9eed82bfca4baa0dc8f",
        "configuration_MERT.py": "ae0ec2bab8f59c724ba9878a7c20b67210189536ea62d34a56775968e9decb03",
        "modeling_MERT.py": "6c3ee73cef6f0c30ef494f88d96f891fa6925ffe663fa391b512f4b57abecc6c",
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
            if got != want:
                sys.exit(f"SHA256 MISMATCH {repo}/{name}: want {want}")


if __name__ == "__main__":
    main()
