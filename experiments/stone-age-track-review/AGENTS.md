# Track review

Read the [root rules](../../AGENTS.md). Run commands here. Keep audio, generated note lists and local catalogs out of Git. Build extra versions in a copy of the site under scratch/. Treat exports as untrusted and check audio filenames before building. Run the headless tests in [README.md](README.md) without opening a window. Record user ideas in [ideas.md](docs/product/ideas.md).

Put work that waits for the user's ear on the listening queue with `tools/queue_add.py`, one question per item, and read answers from `scratch/verdicts.jsonl`: see [listening-queue.md](docs/technical/listening-queue.md).
