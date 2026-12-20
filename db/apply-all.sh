#!/usr/bin/env bash
# Fresh-database rebuild in dependency order. Usage: db/apply-all.sh <container> <user> <db>
set -euo pipefail
c=${1:?container}; u=${2:?user}; d=${3:?db}
cd "$(dirname "$0")"
for f in 00_roles.sql schema.sql 01_opening_stats_view.sql 02_moves_clock_seconds.sql game_summary.sql; do
  echo "== $f"
  docker exec -i "$c" psql -v ON_ERROR_STOP=1 -q -U "$u" "$d" < "$f"
done
