"""Print the provenance table (markdown) for a targets folder and add `grade` to its index.json.

    uv run python -m targets.report scratch/targets/v1
"""
import collections
import json
import sys
from pathlib import Path

from targets.build import grade


def main(folder):
    path = Path(folder) / "index.json"
    data = json.loads(path.read_text())
    rows = ["| midi | grade | tracks | onsets | f0 check | coherence | held-out t0 corr (chance) | tracks used (onsets each) |", "|---|---|---|---|---|---|---|---|"]
    for p, i in sorted(data["notes"].items(), key=lambda kv: int(kv[0])):
        i["grade"] = grade(i)
        by = collections.Counter(s["track"].replace("sabgm_", "") for s in i["sources"])
        v = i.get("validation", {}).get("sabgm_t0", {})
        val = f"{v['held_out_corr']} ({v['null_corr']}), n={v['n']}" if v.get("held_out_corr") is not None else "none"
        used = ", ".join(f"{t}:{n}" for t, n in sorted(by.items(), key=lambda kv: -kv[1]))
        rows.append(f"| {p} | {i['grade']} | {i['tracks']} | {len(i['sources'])} | {i.get('f0_check', '')} | {i.get('coherence_0_4k', '')} | {val} | {used} |")
    path.write_text(json.dumps(data, indent=1))
    print("\n".join(rows))


if __name__ == "__main__":
    main(sys.argv[1])
