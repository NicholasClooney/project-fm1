# Publish transcriptions and store binaries in Git LFS

On 2026-12-23 the user approved publishing hand-written and transcribed notes. This replaces the [import exclusions](public-repo-exclusions.md).

Keep JSON readable in Git and use Git LFS for all experiment binaries, including MIDI and FM1 voices. The t1 v3.5 simulator bass is the only audio exception because restoration needs it and it contains no recording. Amend only the nested ignore rule in the [verbatim bundle](keep-handover-verbatim.md) to allow that file.

Keep drum cuts, mixes and all other audio local. Rebuild the pickle locally to avoid loading untrusted code. See the [file list and checks](../technical/git-exclusions.md).
