#!/bin/bash
# Restart-on-crash wrapper: reruns the (resumable) driver until it writes FINISHED or the deadline passes.
# usage (repo root): nohup caffeinate -i tools/marinas/night.sh scratch/marinas-lab/night 07:30 > scratch/marinas-lab/night.out 2>&1 &
OUT=${1:-scratch/marinas-lab/night}; UNTIL=${2:-07:30}; shift 2
PY=scratch/marinas-lab/venv/bin/python
mkdir -p "$OUT"
# fix the deadline once so restarts after midnight keep the same target
[ -f "$OUT/until.txt" ] || $PY -c "from tools.marinas.night import parse_until;print(parse_until('$UNTIL').isoformat())" > "$OUT/until.txt"
while [ ! -f "$OUT/FINISHED" ]; do
  $PY -m tools.marinas.night run --out "$OUT" --until "$(cat "$OUT/until.txt")" "$@" 2>> "$OUT/stderr.log"
  [ -f "$OUT/FINISHED" ] || sleep 20
done
