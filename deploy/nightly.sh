#!/bin/bash
cd /opt/stacks/chess-db || exit 1
source venv/bin/activate
set -a; source .env; set +a
exec 9>/tmp/chess-nightly.lock
flock -n 9 || { echo "already running, exiting"; exit 1; }
rc=0
fail() { echo "$1 FAILED"; rc=1; }
echo "== $(date) ingest"
python3 ingest.py --incremental || fail ingest
echo "== clock backfill"
python3 03_clock_backfill.py || fail clock
if pgrep -x stockfish >/dev/null; then
  echo "== analysis skipped: Stockfish already running (bulk run)"
else
  echo "== analyze"
  nice -n 19 taskset -c 3 python3 -u analyze_tier2.py || fail analyze
fi
echo "== refresh stats view"
docker exec chess-db psql -U "$CHESS_DB_USER" "$CHESS_DB_NAME" -c "REFRESH MATERIALIZED VIEW CONCURRENTLY game_summary" || fail refresh
echo "== done $(date) rc=$rc"
exit $rc
