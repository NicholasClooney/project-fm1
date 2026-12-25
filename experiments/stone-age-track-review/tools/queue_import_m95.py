#!/usr/bin/env python3
"""Fold M95's two-bar sample-drum review into the listening queue.

Reads the review folder that stone-age-decode's t1_sample_review.py wrote (index.html
plus m4a files) and adds, per drum sound:

- one item "is ours the same as the original?" (A original, B ours, default same);
- one item per alternative sample (reference original, A ours, B the alternative, default A).

    python3 -I tools/queue_import_m95.py ~/Desktop/stone-age-listen/t1-v3.6-sampledrums/review
    python3 -I tools/queue_import_m95.py <review> --round r2   # after the review was rebuilt
"""
import argparse
import html
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import listening_queue as lq  # noqa: E402
from queue_add import DEFAULT_DATA  # noqa: E402

SECTION = re.compile(r'<section data-sound="([^"]+)">(.*?)</section>', re.S)
PLAYER = re.compile(r'<div class="p"><span>(.*?)</span><audio[^>]*src="([^"]+)"')


def parse_review(text):
    """The sounds of a review page: name, description, check text and two-bar players."""
    sounds = []
    for name, body in SECTION.findall(text):
        title = re.search(r"<small>(.*?)</small>", body)
        meta = re.search(r'<p class="m">(.*?)</p>', body)
        bars = body.split("<details>")[0]
        players = [(html.unescape(label), src) for label, src in PLAYER.findall(bars)]
        sounds.append({
            "name": name,
            "title": html.unescape(title.group(1)) if title else name,
            "meta": html.unescape(meta.group(1)) if meta else "",
            "original": next((p for p in players if p[1].endswith("_bars_original.m4a")), None),
            "ours": next((p for p in players if p[1].endswith("_bars_ours.m4a")), None),
            "alts": [p for p in players if re.search(r"_bars_alt\d+\.m4a$", p[1])],
        })
    return sounds


def import_review(review_dir, data_dir, *, mission="M95", owner=None, round_name=None, now=None):
    """Add the review's items. With a round name, the mission's earlier drum items are superseded."""
    review_dir = Path(review_dir)
    extra = {"now": now} if now else {}
    sounds = [s for s in parse_review((review_dir / "index.html").read_text(encoding="utf-8"))
              if s["original"] and s["ours"]]
    prefix = mission.lower() + (f"-{round_name}" if round_name else "")
    if round_name:
        old = [item["id"] for item in lq.load_items(data_dir)
               if item["mission"] == mission and item.get("group", "").startswith("t1 drums: ")]
        lq.supersede(data_dir, old, f"replaced by round {round_name}", **extra)
    added = []
    for sound in sounds:
        name, group = sound["name"], f"t1 drums: {sound['name']}"
        common = dict(mission=mission, owner=owner, group=group, check=sound["meta"], **extra)
        added.append(lq.add_item(
            data_dir, item_id=f"{prefix}-{name}", a=review_dir / sound["original"][1],
            b=review_dir / sound["ours"][1], default="same",
            question=f"{sound['title']}: over two bars, in this sound's band, is ours (B) the same as the original (A)?",
            label_a=sound["original"][0], label_b=sound["ours"][0], **common))
        for n, (label, src) in enumerate(sound["alts"], 1):
            added.append(lq.add_item(
                data_dir, item_id=f"{prefix}-{name}-alt{n}", ref=review_dir / sound["original"][1],
                a=review_dir / sound["ours"][1], b=review_dir / src, default="A",
                question=f"{sound['title']}: which is closer to the original, ours as it is (A) or with the other sample (B)?",
                label_ref=sound["original"][0], label_a=sound["ours"][0], label_b=label, **common))
    return added


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("review_dir")
    parser.add_argument("--mission", default="M95")
    parser.add_argument("--owner")
    parser.add_argument("--round", dest="round_name", help="name of a later round, for example r2: the "
                        "mission's earlier drum items are marked superseded and the new ids carry the name")
    parser.add_argument("--data", default=str(DEFAULT_DATA))
    args = parser.parse_args(argv)
    try:
        added = import_review(args.review_dir, args.data, mission=args.mission, owner=args.owner,
                              round_name=args.round_name)
    except (lq.QueueError, OSError) as error:
        print(f"queue_import_m95: {error}", file=sys.stderr)
        return 2
    print(f"added {len(added)} items")
    return 0


if __name__ == "__main__":
    sys.exit(main())
