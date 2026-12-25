#!/usr/bin/env python3
"""Copy settled verdicts from the page's verdict file into the ear-verdict ledger.

A verdict is settled once it is older than --settle-minutes, so a changed mind in the
same sitting writes one row, not two. Each verdict is copied once: rerunning is safe.
The note is the user's own words and is copied as written.

    python3 -I tools/verdicts_settle.py            # write the rows
    python3 -I tools/verdicts_settle.py --dry-run  # only print them
"""
import argparse
import sys
import time
from calendar import timegm
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import listening_queue as lq  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DOC = ROOT.parent / "stone-age-decode" / "docs" / "research" / "ear-verdicts.md"
HEADING = "## Listening queue"
INTRO = ("Answers given with the buttons of the listening-queue page, copied from its verdict file by "
         "`tools/verdicts_settle.py` in stone-age-track-review. Times are UTC.")
TABLE = "| Date | Mission | Heard | Verdict | The user's note | Source |\n|---|---|---|---|---|---|"
BEFORE = "## Built and not yet heard"


def cell(text):
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def row_for(verdict):
    """One ledger row and the key that marks it as copied."""
    key = f"`{verdict['target']}` {verdict['at']}"
    if verdict.get("kind") == "entrance":
        heard = f"{verdict.get('track')} entrance mark at {verdict.get('seconds')} s"
        said = {"new": "new instrument", "not-new": "not new"}.get(verdict["verdict"]) \
            or f"same as `{verdict.get('same_as')}`"
        if verdict.get("name"):
            said += f", named \"{verdict['name']}\""
    else:
        heard = verdict.get("question", "")
        said = verdict["verdict"]
    when = verdict["at"].replace("T", ", ")[:17]
    cells = [when, verdict.get("mission", ""), heard, said, verdict.get("note", ""), f"queue page, {key}"]
    return "| " + " | ".join(cell(c) for c in cells) + " |", key


def settled(verdicts_path, *, now=time.time, settle_minutes=10):
    """The latest verdict per target, oldest first, once it has stood for long enough."""
    latest = lq.latest_verdicts(lq.read_jsonl(verdicts_path)).values()
    limit = now() - 60 * settle_minutes
    done = [v for v in latest if timegm(time.strptime(v["at"], "%Y-%m-%dT%H:%M:%SZ")) <= limit]
    return sorted(done, key=lambda v: v["at"])


def add_rows(text, rows):
    """The ledger text with the rows added to its listening-queue table."""
    if HEADING not in text:
        section = f"{HEADING}\n\n{INTRO}\n\n{TABLE}\n"
        if BEFORE in text:
            text = text.replace(BEFORE, section + "\n" + BEFORE, 1)
        else:
            text = text.rstrip("\n") + "\n\n" + section
    head, _, rest = text.partition(HEADING)
    lines = rest.split("\n")
    last = max(i for i, line in enumerate(lines) if line.startswith("|"))
    lines[last + 1:last + 1] = rows
    return head + HEADING + "\n".join(lines)


def settle(verdicts_path, doc_path, *, now=time.time, settle_minutes=10, dry_run=False):
    doc_path = Path(doc_path)
    text = doc_path.read_text(encoding="utf-8")
    rows = [row for row, key in map(row_for, settled(verdicts_path, now=now, settle_minutes=settle_minutes))
            if key not in text]
    if rows and not dry_run:
        doc_path.write_text(add_rows(text, rows), encoding="utf-8")
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--verdicts", default=str(ROOT / "scratch" / "verdicts.jsonl"))
    parser.add_argument("--doc", default=str(DEFAULT_DOC))
    parser.add_argument("--settle-minutes", type=float, default=10)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    rows = settle(args.verdicts, args.doc, settle_minutes=args.settle_minutes, dry_run=args.dry_run)
    for row in rows:
        print(row)
    print(f"{len(rows)} verdicts {'would be ' if args.dry_run else ''}copied to {args.doc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
