"""The rated items: every rated candidate in the rounds listed in a rounds.json, with its audio and its round's original.

rounds.json is a list of {"round": N, "results": RESULTS.json, "audio": DIR}; DIR holds <id>.wav and original.wav.
Paths are relative to the working directory. Unrated candidates and missing audio are skipped.
"""
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Item:
    round: int
    id: str
    rating: float
    wav: Path
    original: Path


def load_items(rounds_json):
    items = []
    for spec in json.loads(Path(rounds_json).read_text()):
        audio = Path(spec["audio"])
        results = json.loads(Path(spec["results"]).read_text())
        for cid, v in results["by_id"].items():
            wav = audio / f"{cid}.wav"
            if v.get("rating") is None or not wav.exists():
                continue
            items.append(Item(int(spec["round"]), cid, float(v["rating"]), wav, audio / "original.wav"))
    return items


def unique_wavs(items):
    return sorted({p for it in items for p in (it.wav, it.original)})
