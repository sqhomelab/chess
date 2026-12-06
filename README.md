]133;C]133;C]133;C# chess-analytics

Personal chess.com game analysis system. Pulls full game history, runs
Stockfish analysis, tags common blunder motifs, tracks opening performance,
and shows results in a Streamlit stats dashboard.
Dashboard runs on the homelab (port 8501, LAN and Tailscale); it may move
behind Traefik later.

**Status:** running. About 17.5K games ingested; a nightly timer pulls new
games, backfills clocks, analyzes them and refreshes the game_summary view.
All Stockfish analysis is a single depth-16 pass. The motif classifier has
been run across all analyzed games. Backups go to B2 via restic, and
Discord alerts report job success and failure. See `runbooks/reference/`
and `runbooks/procedures/` (the July files there are a historical decisions log).

## Scope (v1)

- **Ingestion:** DONE. Full chess.com history pulled via the public API,
  stored in Postgres (dedicated `chess-db` instance, separate from Immich,
  same host). Raw PGN stored per-game (`games.pgn`) -- no need to re-fetch
  from chess.com for anything derivable from PGN (e.g. clock times).
- **Stockfish analysis:** DONE. Single depth-16 pass over all games (tiers
  merged on 2026-12-05, so every `move_analysis` row is tier 2). The nightly
  job analyzes new games.
- **Clock-time data:** DONE. `%clk` is parsed from `games.pgn` into
  `moves.clock_seconds` by `ingestion/03_clock_backfill.py`; the nightly job
  backfills only games with NULL clocks (8 games have no `%clk`).
- **Opening stats:** DONE (basic), color-split by white/black added
  2026-07-25. Currently uses chess.com's own `eco_code`/`eco_name` per
  game, not a separate lichess-org ECO mapping -- gated on N>=30
  games/opening/color before surfacing a lesson suggestion. Deeper
  variation-level granularity (e.g. distinguishing "Sicilian" from
  "Sicilian Dragon") is a known gap, not yet solved.
- **Win-probability model:** DONE (`analysis/02_win_probability.py`),
  based on Lichess's published logistic formula. Confirmed `eval_cp` is
  stored side-to-move-relative (not White-relative) in this schema;
  module accounts for this. Needed for eval-swing / comeback / throw
  stats, not yet built on top of this.
- **Motif detection:** DONE (v1). `analysis/04_motif_classifier.py` tags
  hanging_piece and fork on both players' moves (thresholds 50 cp mistake,
  100 cp blunder), run across all analyzed games. Most blunders remain
  untagged and mates are not tagged. Run with `--tier 2`; it deletes and
  re-inserts the tags for that tier.
- **Opening explorer:** NOT STARTED. Needs a new position-indexed table
  (keyed by FEN-prefix or move-sequence) -- not covered by current schema.
  Biggest single remaining schema lift.
- **Drift detection:** NOT STARTED. Per-motif blunder rate by month,
  flags flat/rising trends.
- **Dashboard:** DONE (v1). Streamlit stats dashboard (tabs: Overview, How I
  lose, Missed chances, Openings) reads the `game_summary` materialized view
  through a limited Postgres role. Runs as container `chess-dashboard` on port
  8501. The puzzle queue and coaching logic were dropped. Grafana ops panels
  are not built; Discord alerts cover job status.
- **Data retention:** full history ingested and kept; games tagged with a
  `skill_era` field (currently date-threshold based).

## Explicitly out of scope (v1)

- Puzzle export/generation - suggestions only (motif + lesson type), no
  puzzle file output.
- auxlab / GCP - dropped due to free-tier CPU/egress constraints, homelab
  only.
- Redis - not justified at this scale; job status tracked in Postgres
  (`analysis_checkpoints`) instead.
- Machine learning predictions (win-prob-from-move-N, blunder-by-clock-time,
  style-fit, etc.) - explicitly shelved as premature; dataset too small
  until the dashboard's been live a while.

## Stack

- Python (venv + pip)
- Postgres 16 (alpine image, dedicated instance separate from Immich)
- python-chess + Stockfish
- Streamlit dashboard (container, port 8501; may move behind Traefik later)

## Future (light, no date)

- Migrate Postgres from the alpine image to a Debian-based image, on 16 or whichever major is best at the time. Use pg_dump and restore into a new container, not a data-directory copy (musl vs glibc collations).
- Possibly put the dashboard behind Traefik.

## License

MIT (see LICENSE).
