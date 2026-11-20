#!/bin/bash
cd /opt/stacks/chess-db || exit 1
source venv/bin/activate
set -a; source .env; set +a
exec 9>/tmp/chess-nightly.lock
flock -n 9 || { echo "already running, exiting"; exit 0; }
echo "== $(date) ingest"
python3 ingest.py --incremental || echo "ingest FAILED"
echo "== clock backfill"
python3 03_clock_backfill.py || echo "clock FAILED"
if pgrep -x stockfish >/dev/null; then
  echo "== analysis skipped: Stockfish already running (bulk run)"
else
  echo "== analyze"
  nice -n 19 taskset -c 3 python3 -u analyze_tier2.py || echo "analyze FAILED"
fi
echo "== done $(date)"
