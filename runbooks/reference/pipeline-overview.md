# Pipeline overview (chess-analytics)

## Where things live
- Repo: /home/xlt/chess-analytics (code, SQL, deploy copies, runbooks).
- Runtime dir: /opt/stacks/chess-db/ (compose, .env, nightly.sh, backup/, venv, logs). Separate from the repo.
- DB: container chess-db (postgres:16-alpine), port 5433, database chess_analytics.
- Access: source .env, then docker exec -it chess-db psql -U "$CHESS_DB_USER" "$CHESS_DB_NAME"
- Scripts need: set -a && source .env && set +a, and source venv/bin/activate (python-chess lives in the venv).

## Nightly flow (chess-nightly.timer, 01:30 AST, runs /opt/stacks/chess-db/nightly.sh)
1. ingest --incremental: last 2 months from chess.com, retry on 429.
2. Clock backfill: only games with NULL clocks (8 games have no %clk).
3. Stockfish analysis (depth 16): only games missing analysis, one thread, nice, skipped if a bulk run is active.
4. REFRESH of the game_summary materialized view.
- flock prevents overlap. Log: nightly.log. Timer is Persistent=true.

## Data model (short)
- games, moves, move_analysis (all tier 2 since the 2026-12-05 merge), blunder_motifs, analysis_checkpoints.
- game_summary: materialized view, one row per game from my side. Refreshed nightly.
- puzzle_candidates no longer exists live. Legacy puzzle_reviews table (9 rows) still exists live and is not defined in db/*.sql.

## Manual jobs
- Motif classifier: analysis/04_motif_classifier.py --tier 2. It deletes and re-inserts that tier's tags, so --limit is not a safe dry run. Run in tmux, venv on, nice 19.

## Dashboard
- Container chess-dashboard, port 8501 (LAN and Tailscale via ufw), host networking.
- Live compose and .env: /opt/stacks/chess-dashboard. Code: repo dashboard/. Reference compose: deploy/chess-dashboard.docker-compose.yml.
- Rebuild: cd /opt/stacks/chess-dashboard && docker compose up -d --build
- Reads game_summary through the limited Postgres role dash.

## Git
- Push uses the SSH deploy key ~/.ssh/chess_deploy via host alias github-chess.

## Related docs
- reference/discord-alerts.md, procedures/backup-restore.md, incidents/2026-12-05-nightly-dns-failure.md
