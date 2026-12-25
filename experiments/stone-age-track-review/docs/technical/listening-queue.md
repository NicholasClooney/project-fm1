# Listening queue

How the queue page stores items and verdicts, for agents that add items or read answers. The page is `site/queue.html`, served by `tools/queue_server.py`. Nothing here needs tmux-agents.

## Files

All under `scratch/` (gitignored). Game audio never goes into Git.

| Path | Written by | Holds |
|---|---|---|
| `scratch/queue/queue.jsonl` | `tools/queue_add.py` | one item per line |
| `scratch/queue/media/<id>/` | `tools/queue_add.py` | a copy of each item's audio (`a`, `b`, `ref`) |
| `scratch/queue/entrances/<track>/` | `tools/entrances.py` | `entrances.json`, `track.wav`, two clips per mark |
| `scratch/verdicts.jsonl` | the server | one verdict per line, appended |

Files are append-only. The latest line for a target is its verdict; earlier lines stay as history.

A queue line without an `id` is a supersede record, `{supersedes: [ids], reason, at}`: those items were replaced by a newer round. They stay in the file with their verdicts, and the page hides them unless "show superseded" is ticked. `tools/queue_import_m95.py <review> --round r2` writes one for M95's earlier drum items and adds the rebuilt ones as `m95-r2-...`.

An item: `id`, `mission`, `question`, `default` (`A`, `B` or `same`), `files` (`a`, optional `b` and `ref`, each with `src`, `name`, `label`), `check` (`status`: `pass`, `fail` or `none`, and `text`), optional `owner` and `group`, `added`.

A verdict line:

```json
{"at": "2026-12-25T09:30:00Z", "kind": "item", "mission": "M95", "note": "低音不够 deep", "owner": "", "question": "...", "target": "m95-low", "verdict": "B"}
{"at": "2026-12-25T09:31:00Z", "kind": "entrance", "mission": "M99", "name": "shaker", "note": "", "owner": "", "seconds": 5.25, "target": "t0/e03", "track": "t0", "verdict": "new"}
```

Item verdicts are `A`, `B` or `same`. Entrance verdicts are `new`, `same-as` (with `same_as`, an earlier mark of the same track) or `not-new`, with an optional `name`. `note` is the user's own words on one line.

## Server

`GET /api/queue` returns the items and entrance marks with their latest verdicts. `POST /api/verdict` takes `{target, verdict, note}` (plus `name` and `same_as` for entrances), checks it against the queue and appends it. `/queue-data/media/...` and `/queue-data/entrances/...` serve audio only, with byte ranges for Safari. Everything else comes from `site/`.

If a POST fails, the page keeps the answer in the browser's storage, says so on the card, and Copy all still includes it.

## Optional note to the owner

Start the server with `--notify-from <your agent name>` to also send each verdict to the item's `owner` as a quiet `tmux-ask --note`. It is skipped when `tmux-ask` is not on PATH, when the flag is absent, or when the item has no owner, and a failed note never blocks the verdict. The verdict file is the record.

## Mistakes to avoid

- Do not read a verdict as final within minutes of it: the user may change it. `tools/verdicts_settle.py` waits 10 minutes by default.
- When a round is rebuilt, supersede its old items instead of editing or deleting lines.
- One item asks one question. Add two items for two questions.
- A round that fails its automatic check still goes on the queue, with `--check-status fail` and the result in `--check`.
