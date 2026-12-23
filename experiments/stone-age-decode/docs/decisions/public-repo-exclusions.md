# Keep audio, MIDI and note lists out of Git

Decided 2026-12-23, at import. Superseded by [publish-transcriptions.md](publish-transcriptions.md).

The repository is public and the game's music is not ours to publish. Code and docs are committed. Audio of any kind, MIDI files, note lists and the drum cuts from the game recording are gitignored and kept locally in place.

Why: both recreations reuse slices of the original recording for drums, so every full render is game audio; the MIDI and note lists are transcriptions of the game's music.

How to apply: the file list and the pre-commit check are in [../technical/git-exclusions.md](../technical/git-exclusions.md).
