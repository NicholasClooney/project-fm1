---
subject: "feat(fm1-ram-portal): print the session key when launching the portal"
title: "Show the session key in the terminal"
---

- `rust-poc/phase2/launch.py` prints `Session key: XXXXXXXX` and the URL fragment on both a dry run and `--run`, so the page can be opened by hand when the QR does not scan. The key goes to stdout only, never to a file.
- A dry run builds its own key. `--run` builds a new one and prints that one.
