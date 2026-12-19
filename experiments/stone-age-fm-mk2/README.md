# stone-age-fm-mk2

Round 0 of the second Stone Age FM attempt: collect the first listening ratings on a blind review page to calibrate an "ear model".

Run the review page from this folder: `uv run python -m review --round N` (data in `scratch/rounds/roundN`) or plain `uv run python -m review` (data in `scratch/review`, page at http://127.0.0.1:8028/). Placeholder data: `uv run python -m review.make_placeholder`. Details: [docs/technical/review-page.md](docs/technical/review-page.md).
