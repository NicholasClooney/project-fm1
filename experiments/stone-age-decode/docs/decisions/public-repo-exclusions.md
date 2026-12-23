# Original import policy (superseded)

Decided 2026-12-23, at import. Superseded by [publish-transcriptions.md](publish-transcriptions.md).

The initial import excluded all audio and transcriptions because both recreations reused game recordings for drums.

Git now tracks scripts, settings, note lists and t0 analysis JSON directly. Git LFS stores MIDI, `.syx`, `.vced` and the t1 v3.5 simulator bass FLAC. All other audio and pickles stay local. See the [current rules and pre-commit check](../technical/git-exclusions.md).
