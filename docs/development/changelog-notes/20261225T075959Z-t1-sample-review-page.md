---
subject: "feat(stone-age-decode): add a page to judge t1's sample drums by ear"
title: "Review page for t1's sample drums"
---

- `experiments/stone-age-decode/tools/t1_sample_review.py` builds a static page with one row per
  drum sound: the original hit, our sample, an A/B file and up to two other ranked candidates, with
  a verdict, a note and a "Copy all" export. Its `serve` command plays on phones too.
- The page and its audio stay local because they hold game audio. No verdicts have been given yet.
