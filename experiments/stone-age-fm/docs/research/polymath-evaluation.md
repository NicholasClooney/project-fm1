# Polymath evaluation on Apple Silicon

Researched 2026-12-18. Status: concluded (installed and run on sabgm_t1).

**Summary:** Polymath (samim23/polymath) does not install as documented on an arm64 Mac, but it runs after about six dependency fixes (roughly 25 minutes of trial and error). On CPU it took 2:51 for analysis plus Demucs stems of a 2:14 track, and 13:54 with MIDI export. **Verdict: skip it.** It only wraps Demucs, basic-pitch, Crepe, librosa and sf_segmenter, so it adds almost nothing over beat_this + Demucs v4 + essentia, and its pins are the "too hard" part.

**Question:** The user asked why Polymath was called "too hard": does it install and run here, and what does it add beyond beat_this, Demucs v4 and essentia?

**Setup:** Python 3.10.20 uv venv in `~/.cache/fm1-polymath` (outside the repo), commit `49e5643` (main, last pushed 2024-08-17, MIT), no sudo. Input: a copy of `sabgm_t1.ogg` (832 KB, 134 s), converted to mp3 with Homebrew ffmpeg. Nothing from the run is in Git.

## What broke, in order

| # | Error | Workaround |
|---|---|---|
| 1 | `crepe==0.0.13` build fails: `No module named 'pkg_resources'` (new setuptools) | `UV_BUILD_CONSTRAINT` with `setuptools<70` |
| 2 | `basic-pitch==0.2.0` needs `tensorflow<2.10`, which has no arm64 macOS wheel, so the resolver fails | Install basic-pitch with `--no-deps`. Its missing deps (`pretty_midi`, `mir_eval`, `resampy`) go in by hand |
| 3 | `hmmlearn==0.2.8` (pulled by crepe) fails to build | Install `hmmlearn>=0.3` first, then crepe with `--no-deps` |
| 4 | The pinned `tensorflow-macos` resolves to a 2.15.1 stub with no `tensorflow` module | Use `tensorflow==2.15.1` (has arm64 wheels), drop `tensorflow-macos` and `tensorflow-metal`. Metal GPU was not tried |
| 5 | Unpinned numpy 2, numba, scipy break `librosa==0.9.2` (`np.bool` removed) | `numpy==1.23.5`, `numba==0.56.4`, `llvmlite==0.39.1`, `scipy<1.12`; `setuptools<70` at runtime too |
| 6 | Demucs 4.0.0 saves stems with torchaudio 2.11, which needs `torchcodec` | `torch==2.2.2`, `torchaudio==2.2.2` |

Also found: `-a` accepts only a directory of `*.mp3` files in this commit (a single file or `.ogg` raises `NotADirectoryError`; the README says wav too). `-q` (quantise to a tempo) needs the `rubberband` CLI, which is not installed here: it fails with `Failed to execute rubberband`. I did not `brew install` it, so quantising is untested. Venv size is 2.0 GB.

## Downloads

- Demucs `htdemucs_6s` checkpoint `5c90dfd2-34c22ccb.th`, 52 MB, from `dl.fbaipublicfiles.com` (Meta's official host). Polymath uses the 6-stem model: drums, bass, vocals, guitar, piano, other.
- Python packages from PyPI only (TensorFlow 2.15.1, torch 2.2.2, etc.). basic-pitch and Crepe bundle their own weights.

## Result on sabgm_t1 (CPU)

- Analysis plus stems (`-a`): 2:51 wall time. With MIDI (`-m`) from scratch: 13:54, since basic-pitch runs on all 6 stems.
- Output per track: a library WAV, six stem WAVs, and one DB record: tempo 99.38, key "F#3", 18 segments, "timbre", "intensity", "frequency". Key is a Crepe pitch estimate, not a musical key. I did not check these against the music.
- MIDI: six `*_basic_pitch.mid` files, 194 to 426 notes each (even on the drums stem, which holds no real drums for this track). The README says the MIDI timing is fixed to 120 BPM; I did not verify it.

## What it adds over beat_this + Demucs v4 + essentia

Nothing we cannot call directly: stems are Demucs (we can use `htdemucs` 4-stem or 6-stem), beats are librosa (weaker than beat_this), segments are sf_segmenter, key and pitch are Crepe or librosa, and MIDI is basic-pitch. The only extras are the searchable library DB and the tempo-quantise-and-stretch step, which we do not need and which needs rubberband. Everything else would be a worse-pinned copy of tools the other worker installs.

**Outcome:** Do not adopt Polymath. If we want basic-pitch MIDI per stem, install `basic-pitch` on its own (it also needs a TensorFlow 2.15 environment, so run it in a separate venv).
