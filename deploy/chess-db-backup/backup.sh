#!/usr/bin/env bash
set -euo pipefail

cd /opt/stacks/chess-db
set -a && source .env && set +a

DUMP_DIR="/tmp/chess-db-backup"
DUMP_FILE="$DUMP_DIR/chess_analytics.sql.gz"
mkdir -p "$DUMP_DIR"
trap 'rm -f "$DUMP_FILE"' EXIT

# wait up to 10 min for Postgres (covers boot catch-up runs)
timeout 600 bash -c 'until docker exec chess-db pg_isready -q; do sleep 5; done'

docker exec chess-db pg_dump -U "$CHESS_DB_USER" "$CHESS_DB_NAME" | gzip --rsyncable > "$DUMP_FILE"

restic backup "$DUMP_FILE" --tag chess-db
restic forget --tag chess-db --group-by host,tags \
  --keep-daily 14 --keep-weekly 8 --keep-monthly 6 --prune
