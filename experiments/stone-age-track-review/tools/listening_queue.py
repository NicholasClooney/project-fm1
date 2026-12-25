"""Listening queue storage: items waiting for the ear, and the verdicts given on them.

Everything lives under one data directory (default scratch/queue, never in Git):

    queue.jsonl          one item per line, appended by queue_add.py
    media/<id>/...       the audio copied for each item
    entrances/<track>/   entrance candidates and clips, written by entrances.py
    verdicts.jsonl       one verdict per line, appended by the page's server

Files are append-only. The latest verdict for an item wins. A queue line without an
`id` is a supersede record: it names items that a newer round replaced.
"""
import json
import re
import shutil
import time
from pathlib import Path

AUDIO_SUFFIXES = {".m4a", ".mp3", ".wav", ".ogg", ".flac", ".aac"}
ITEM_VERDICTS = ("A", "B", "same")
ENTRANCE_VERDICTS = ("new", "same-as", "not-new")
CHECK_STATUSES = ("pass", "fail", "none")
SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")


class QueueError(ValueError):
    pass


def utc_stamp(now):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))


def read_jsonl(path):
    path = Path(path)
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue  # a torn last line must not hide the rest
    return rows


def append_jsonl(path, row):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "item"


def one_line(text, limit=2000):
    return re.sub(r"\s+", " ", str(text or "")).strip()[:limit]


def load_items(data_dir):
    """Every item ever added, oldest first, each marked with what superseded it, if anything."""
    items, replaced = [], {}
    for row in read_jsonl(Path(data_dir) / "queue.jsonl"):
        if "id" in row:
            items.append(row)
        else:
            for item_id in row.get("supersedes", []):
                replaced[item_id] = {"reason": row.get("reason", ""), "at": row.get("at", "")}
    for item in items:
        item["superseded"] = replaced.get(item["id"])
    return items


def supersede(data_dir, item_ids, reason, *, now=time.time):
    """Mark items as replaced by a newer round. They stay in the file, with their verdicts."""
    live = {item["id"] for item in load_items(data_dir) if not item["superseded"]}
    item_ids = [item_id for item_id in item_ids if item_id in live]
    if item_ids:
        append_jsonl(Path(data_dir) / "queue.jsonl",
                     {"supersedes": item_ids, "reason": one_line(reason, 200), "at": utc_stamp(now())})
    return item_ids


def add_item(data_dir, *, mission, question, a, b=None, ref=None, default="A", check=None,
             check_status="none", owner=None, label_a=None, label_b=None, label_ref=None,
             group=None, item_id=None, now=time.time):
    """Add one item and copy its audio into the data directory. Returns the item."""
    data_dir = Path(data_dir)
    mission = one_line(mission, 40)
    question = one_line(question, 400)
    if not mission or not question:
        raise QueueError("an item needs a mission and one question")
    if default not in ITEM_VERDICTS:
        raise QueueError("default must be A, B or same")
    if check_status not in CHECK_STATUSES:
        raise QueueError("check status must be pass, fail or none")
    if default == "B" and not b:
        raise QueueError("default B needs a B file")
    existing = {row["id"] for row in load_items(data_dir)}
    if item_id is None:
        base = f"{slug(mission)}-{slug(question)}"
        item_id, n = base, 2
        while item_id in existing:
            item_id, n = f"{base}-{n}", n + 1
    if not SAFE_ID.match(item_id):
        raise QueueError(f"bad item id: {item_id}")
    if item_id in existing:
        raise QueueError(f"item {item_id} is already in the queue")
    files = {}
    for key, source in (("ref", ref), ("a", a), ("b", b)):
        if not source:
            continue
        source = Path(source)
        if source.suffix.lower() not in AUDIO_SUFFIXES:
            raise QueueError(f"{source.name}: not an audio file")
        if not source.is_file():
            raise QueueError(f"{source}: no such file")
        target = data_dir / "media" / item_id / f"{key}{source.suffix.lower()}"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        files[key] = {"src": f"media/{item_id}/{target.name}", "name": source.name}
    files["a"]["label"] = one_line(label_a, 200) or "A"
    if "b" in files:
        files["b"]["label"] = one_line(label_b, 200) or "B"
    if "ref" in files:
        files["ref"]["label"] = one_line(label_ref, 200) or "Reference"
    item = {
        "id": item_id, "mission": mission, "question": question, "default": default,
        "files": files, "check": {"status": check_status, "text": one_line(check, 400)},
        "owner": one_line(owner, 80), "group": one_line(group, 80), "added": utc_stamp(now()),
    }
    append_jsonl(data_dir / "queue.jsonl", item)
    item["superseded"] = None
    return item


def load_entrances(data_dir):
    """Every track that has entrance candidates, keyed by track id."""
    tracks = {}
    root = Path(data_dir) / "entrances"
    if root.is_dir():
        for path in sorted(root.glob("*/entrances.json")):
            try:
                tracks[path.parent.name] = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
    return tracks


def latest_verdicts(rows):
    latest = {}
    for row in rows:
        if "target" in row:
            latest[row["target"]] = row
    return latest


def queue_state(data_dir, verdicts_path):
    """What the page shows: items and entrance candidates, each with its latest verdict."""
    latest = latest_verdicts(read_jsonl(verdicts_path))
    items = load_items(data_dir)
    for item in items:
        item["verdict"] = latest.get(item["id"])
    tracks = load_entrances(data_dir)
    for track_id, track in tracks.items():
        for entrance in track.get("entrances", []):
            entrance["verdict"] = latest.get(f"{track_id}/{entrance['id']}")
    return {"items": items, "entrances": tracks}


def record_verdict(data_dir, verdicts_path, payload, *, now=time.time):
    """Check one verdict from the page and append it. Returns the stored row."""
    if not isinstance(payload, dict):
        raise QueueError("a verdict is a JSON object")
    target = str(payload.get("target", ""))
    verdict = payload.get("verdict")
    note = one_line(payload.get("note"))
    row = {"target": target, "verdict": verdict, "note": note, "at": utc_stamp(now())}
    if "/" in target:
        track_id, _, entrance_id = target.partition("/")
        track = load_entrances(data_dir).get(track_id)
        ids = [e["id"] for e in (track or {}).get("entrances", [])]
        if entrance_id not in ids:
            raise QueueError(f"unknown entrance: {target}")
        if verdict not in ENTRANCE_VERDICTS:
            raise QueueError("an entrance verdict is new, same-as or not-new")
        row.update(kind="entrance", track=track_id, name=one_line(payload.get("name"), 80))
        if verdict == "same-as":
            same_as = str(payload.get("same_as", ""))
            if same_as not in ids or ids.index(same_as) >= ids.index(entrance_id):
                raise QueueError("same-as needs an earlier entrance of the same track")
            row["same_as"] = same_as
        entrance = track["entrances"][ids.index(entrance_id)]
        row["seconds"] = entrance.get("seconds")
        row["mission"] = track.get("mission", "")
        row["owner"] = track.get("owner", "")
    else:
        item = next((i for i in load_items(data_dir) if i["id"] == target), None)
        if item is None:
            raise QueueError(f"unknown item: {target}")
        if verdict not in ITEM_VERDICTS or (verdict == "B" and "b" not in item["files"]):
            raise QueueError("a verdict is A, B or same")
        row.update(kind="item", mission=item["mission"], owner=item.get("owner", ""),
                   question=item["question"])
    append_jsonl(verdicts_path, row)
    return row


def verdict_line(row, item=None):
    """One verdict as a line of plain text, for notes and for Copy all."""
    if row.get("kind") == "entrance":
        said = {"new": "new instrument", "not-new": "not new"}.get(row["verdict"]) or f"same as {row.get('same_as')}"
        text = f"{row.get('mission') or 'entrances'} {row['target']} at {row.get('seconds')} s: {said}"
        if row.get("name"):
            text += f", named \"{row['name']}\""
    else:
        text = f"{row.get('mission', '')} {row['target']}: {row['verdict']}"
        if row.get("question"):
            text += f" ({row['question']})"
    if row.get("note"):
        text += f" | {row['note']}"
    return text.strip()
