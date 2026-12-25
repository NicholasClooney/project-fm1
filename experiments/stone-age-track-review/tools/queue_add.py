#!/usr/bin/env python3
"""Add one item to the listening queue.

    python3 -I tools/queue_add.py --mission M95 --question "Which conga is closer?" \
        --ref original.m4a --a ours.m4a --b other.m4a --default A \
        --check "template distance 6.3 dB" --check-status fail

The audio is copied under scratch/queue/media/. Nothing here goes into Git.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import listening_queue as lq  # noqa: E402

DEFAULT_DATA = Path(__file__).resolve().parent.parent / "scratch" / "queue"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--mission", required=True, help="mission ID, for example M95")
    parser.add_argument("--question", required=True, help="the one question this item asks")
    parser.add_argument("--a", required=True, help="audio file A")
    parser.add_argument("--b", help="audio file B")
    parser.add_argument("--ref", help="reference audio played before A and B, for example the original")
    parser.add_argument("--default", default="A", choices=lq.ITEM_VERDICTS,
                        help="the answer that applies if none comes")
    parser.add_argument("--label-a", help="what A is")
    parser.add_argument("--label-b", help="what B is")
    parser.add_argument("--label-ref", help="what the reference is")
    parser.add_argument("--check", help="the automatic check's result, shown on the item")
    parser.add_argument("--check-status", default="none", choices=lq.CHECK_STATUSES,
                        help="a failed check is still shown to the user")
    parser.add_argument("--owner", help="agent to tell when a verdict arrives (optional, needs tmux-agents)")
    parser.add_argument("--group", help="heading that keeps related items together")
    parser.add_argument("--id", dest="item_id", help="item id; made from mission and question if left out")
    parser.add_argument("--data", default=str(DEFAULT_DATA), help="queue data directory")
    args = parser.parse_args(argv)
    try:
        item = lq.add_item(args.data, mission=args.mission, question=args.question, a=args.a, b=args.b,
                           ref=args.ref, default=args.default, check=args.check,
                           check_status=args.check_status, owner=args.owner, label_a=args.label_a,
                           label_b=args.label_b, label_ref=args.label_ref, group=args.group,
                           item_id=args.item_id)
    except lq.QueueError as error:
        print(f"queue_add: {error}", file=sys.stderr)
        return 2
    print(f"added {item['id']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
