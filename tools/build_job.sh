#!/bin/bash
# Full build (all pieces and the glossary, or the pieces named), as a job for
# tmux: Typst takes minutes on the longer pieces.
# Usage: bash tools/build_job.sh LOG [PIECE ...] 2>&1 | tee -ai LOG
set -u
log=$1; shift
cd "$(dirname "$0")/.."
child=; health=
stop() { [ -n "$child" ] && kill -TERM $child 2>/dev/null; wait $child 2>/dev/null
         [ -n "$health" ] && { pkill -P $health 2>/dev/null; kill $health 2>/dev/null; }
         echo "== stopped by signal ($(date '+%F %H:%M:%S'))" >> "$log"; exit 130; }
trap stop INT TERM HUP
step() { timeout "$@" & child=$!; wait $child; local rc=$?; child=; return $rc; }
( while sleep 60; do
    pid=$(pgrep -n typst)
    echo "-- health $(date '+%H:%M:%S'): typst cpu,rss(KB),time: $([ -n "$pid" ] && ps -o %cpu=,rss=,time= -p $pid)" \
         "| swap: $(sysctl -n vm.swapusage | awk '{print $6}')" >> "$log"
  done ) & health=$!
echo "== start $(date '+%F %H:%M:%S'): build ${*:-all pieces}"
PYTHONUNBUFFERED=1 step 60m .venv/bin/python tools/build.py "$@"
rc=$?
pkill -P $health 2>/dev/null; kill $health 2>/dev/null
echo "== done $(date '+%F %H:%M:%S'), exit $rc"
