#!/bin/bash
# Tesseract cross-check of one piece, as a job for tmux. Resumable: page
# images and OCR results are cached in WORK, so a rerun skips what is done.
# Usage: bash tools/ocr_job.sh PDF FIRST_PDF_PAGE LAST_PDF_PAGE WORK LOG 2>&1 | tee -ai LOG
set -u
pdf=$1; a=$2; b=$3; work=$4; log=$5
cd "$(dirname "$0")/.."
mkdir -p "$work"
child=; health=
stop() { [ -n "$child" ] && kill -TERM $child 2>/dev/null; wait $child 2>/dev/null
         [ -n "$health" ] && { pkill -P $health 2>/dev/null; kill $health 2>/dev/null; }
         echo "== stopped by signal ($(date '+%F %H:%M:%S'))" >> "$log"; exit 130; }
trap stop INT TERM HUP
step() { timeout "$@" & child=$!; wait $child; local rc=$?; child=; return $rc; }
( while sleep 120; do
    pid=$(pgrep -nf tools/ocr_check.py)
    echo "-- health $(date '+%H:%M:%S'): ocr_check cpu,rss(KB),time: $([ -n "$pid" ] && ps -o %cpu=,rss=,time= -p $pid)" \
         "| swap: $(sysctl -n vm.swapusage | awk '{print $6}')" >> "$log"
  done ) & health=$!
echo "== start $(date '+%F %H:%M:%S'): OCR check of PDF pages $a-$b"
PYTHONUNBUFFERED=1 step 30m .venv/bin/python tools/ocr_check.py "$pdf" "$a" "$b" "$work"
rc=$?
pkill -P $health 2>/dev/null; kill $health 2>/dev/null
echo "== done $(date '+%F %H:%M:%S'), exit $rc"
