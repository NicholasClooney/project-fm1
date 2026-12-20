# Stem separation and transcription toolchain

Summary: demucs 4.1.0 (stem separation) and basic-pitch 0.4.0 (audio to MIDI) live in two isolated venvs under `scratch/tools/` (gitignored). Pins are hashed, wheels only. `tools/run_stems.py` chains them with a cache.

## Setup

Run from `experiments/stone-age-fm-mk2/`. Keep every cache inside `scratch/tools/`:

```
export UV_CACHE_DIR=$PWD/scratch/tools/uv-cache TORCH_HOME=$PWD/scratch/tools/torch HF_HOME=$PWD/scratch/tools/hf XDG_CACHE_HOME=$PWD/scratch/tools/xdg
uv venv --python 3.12 scratch/tools/demucs-venv
uv venv --python 3.10 scratch/tools/bp-venv
uv pip sync --python scratch/tools/demucs-venv/bin/python --require-hashes --only-binary :all: tools/requirements/demucs.txt
uv pip sync --python scratch/tools/bp-venv/bin/python --require-hashes --only-binary :all: tools/requirements/basic-pitch.txt
```

Recompile with `uv pip compile --generate-hashes --only-binary :all: --python-platform aarch64-apple-darwin --python-version 3.12|3.10 tools/requirements/X.in -o tools/requirements/X.txt`. The `.in` files, not the venvs, are the source of truth.

## Vetted wheels

Both are pure Python with no setup or post-install hooks, no `.pth`, no native code. Checked with `unzip -l` before install.

| Wheel | sha256 |
|---|---|
| `demucs-4.1.0-py3-none-any.whl` | `4916a804702033ce934a6cdfa7e38dde03f7a7a6e85f41d0120eefe9e2966758` |
| `basic_pitch-0.4.0-py2.py3-none-any.whl` | `738adb503aae7fdfc7d1e1511aa0ce35052315f260a19531ef4c356708425db0` |

basic-pitch bundles its models in the wheel (about 1.9 MB: ONNX, TFLite, SavedModel, CoreML). On macOS with Python 3.10 it runs the CoreML one; TensorFlow, TFLite and ONNX warnings are expected and harmless.

Two extra pins beyond the two packages (not loosened versions): `numpy` for demucs (it only declares numpy for Intel Macs but imports it everywhere), and `setuptools<81` for basic-pitch (`resampy<0.4.3` imports `pkg_resources`).

## Demucs weights

Default model `htdemucs` only. demucs 4.1.0 `get_model` loads it from HuggingFace through `demucs/hf.py` (not the older `remote/files.txt` URLs):

- Repo: `adefossez/HTDemucs`, revision `cbc8a9b1a87023b7fd74e7b3412e6321c0eab003`.
- `955717e8.safetensors`: 84,025,440 bytes, sha256 `d9fa14133cfcc034a6758923bb3a8ca9f8dfd0b582134643bbf83f72c17576dd`.
- `htdemucs.yaml`: 21 bytes, sha256 `239c445d0b14454d541ad8bd9bb271c9e536d267e8a4625208744cbb2e7bb66c`.
- Cached in `scratch/tools/hf` (`HF_HOME`). Licence of the weights is unclear: research use only, do not redistribute or ship them.

Note: `TORCH_HOME` alone does not capture this download. Set `HF_HOME` too, or the weights land in `~/.cache/huggingface`.

## Run

```
python3 tools/run_stems.py scratch/review/original.wav [--force]
```

Output goes to `scratch/stems/<sha256[:16] of the input>/`: `stems/{drums,bass,other,vocals}.wav`, `midi/<stem>.mid`, `meta.json`. A repeat run on the same bytes prints `cached:` and does nothing. The script sets `HF_HUB_OFFLINE=1`, so it never touches the network. A 5.85 s window takes about 15 s on CPU.

## Embedding models (CLAP and MERT, research only)

Summary: `scratch/tools/embed-venv` (Python 3.12) holds torch and transformers for the embedding benchmark ([embedding-benchmark.md](../research/embedding-benchmark.md)). Approved by main on 20 Dec 2026 with the conditions below. Source of truth: `tools/requirements/embed.in` (every package pinned, including numpy, scipy and soundfile) and `embed.txt` (hashed lock, wheels only).

```
export UV_CACHE_DIR=$PWD/scratch/tools/uv-cache HF_HOME=$PWD/scratch/tools/hf
uv venv --python 3.12 scratch/tools/embed-venv
uv pip sync --python scratch/tools/embed-venv/bin/python --require-hashes --only-binary :all: tools/requirements/embed.txt
scratch/tools/embed-venv/bin/python -I embed/fetch_weights.py      # pinned revisions, stops on any sha256 mismatch
HF_HUB_OFFLINE=1 scratch/tools/embed-venv/bin/python -I embed/convert_weights.py
HF_HUB_OFFLINE=1 scratch/tools/embed-venv/bin/python -m embed.extract clap   # then mert
scratch/tools/embed-venv/bin/python -m embed.benchmark
```

Set `HF_HUB_OFFLINE=1` for every run after the download. The venv's only `.pth` files are the standard `_virtualenv.pth` and `distutils-precedence.pth`.

| Weights | Revision | File | Size | sha256 | Licence |
|---|---|---|---|---|---|
| CLAP `laion/larger_clap_music` | `a0b4534a14f58e20944452dff00a22a06ce629d1` | `pytorch_model.bin` | 776,444,665 B | `5c289311f4a030d768af7ffbfdecd01b008aa64824211899a4e59f4f9d154fd1` | apache-2.0 |
| MERT `m-a-p/MERT-v1-95M` | `12af15fef9d0ac838c3f475bfbbf26d2060dd4f5` | `pytorch_model.bin` | 377,552,987 B | `a2b8b747f72c06e0595aeae41ae5473f4364938c6b39b2c58be38c48e6bd3fcd` | cc-by-nc-4.0 |
| MERT code | same | `modeling_MERT.py` | 18,033 B | `6c3ee73cef6f0c30ef494f88d96f891fa6925ffe663fa391b512f4b57abecc6c` | cc-by-nc-4.0 |
| MERT code | same | `configuration_MERT.py` | 5,340 B | `ae0ec2bab8f59c724ba9878a7c20b67210189536ea62d34a56775968e9decb03` | cc-by-nc-4.0 |

The small config, tokenizer and preprocessor files are fetched at the same revisions (their sha256 are printed by `fetch_weights.py`). MERT's 1.3 GB fairseq checkpoint is not downloaded. **MERT's licence is research use only: never ship or redistribute the weights or anything derived from them.**

- Both weights exist only as pickle `.bin`. `convert_weights.py` loads them with `torch.load(weights_only=True)` and re-saves safetensors in `scratch/tools/embed-models/{clap,mert}/`; only those are used.
- MERT custom code was read in full: pure model definition on top of transformers' Hubert classes, no network, no exec, no subprocess; the only optional import is `nnAudio` (CQT, off in this config). It loads from the local folder with `trust_remote_code=True`, never from the hub id. Do not point `trust_remote_code` at the hub.
- transformers 5 collects hidden states with decorators that MERT's own `forward` lacks, so `embed/extract.py` hooks the encoder layers instead of using `output_hidden_states`.
- Python in this venv: run our own `embed` code without `-I` (isolated mode ignores the working directory); use `-I` for the download and convert scripts.
