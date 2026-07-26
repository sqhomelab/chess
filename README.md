# chess-analytics

Personal chess.com game analysis system. Pulls full game history, runs
Stockfish analysis in two tiers, tags common blunder motifs, tracks opening
performance, and flags whether specific mistakes are recurring over time.
Dashboard served behind Traefik on homelab.

**Status:** actively building. Ingestion complete (16,391 games / 1,129,833
moves pulled from chess.com). Tier 1 Stockfish analysis ~complete (500-game
baseline). Clock-time backfill in progress. See `runbooks/procedures/` for
the running decisions log.

## Scope (v1)

- **Ingestion:** DONE. Full chess.com history pulled via the public API,
  stored in Postgres (dedicated `chess-db` instance, separate from Immich,
  same host). Raw PGN stored per-game (`games.pgn`) -- no need to re-fetch
  from chess.com for anything derivable from PGN (e.g. clock times).
- **Tier 1 analysis:** DONE (~500-game baseline, shallow Stockfish pass).
- **Tier 2 analysis:** NOT STARTED. Deep, depth-capped, checkpointed
  Stockfish pass across full 16,391-game history, to run as a background
  job once tier 1 completes. Immich ML concurrency limited (not fully
  paused) for the duration on a 2015 quad-core homelab box; expected
  1-3 weeks continuous.
- **Clock-time data:** IN PROGRESS. chess.com's PGN includes `%clk`
  annotations (confirmed present, decimal-second precision); backfill
  script (`ingestion/03_clock_backfill.py`) parses these from the
  already-stored `games.pgn` into a new `moves.clock_seconds` column --
  needed for time-trouble-loss analysis.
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
- **Motif detection:** NOT STARTED. `blunder_motifs` table exists in
  schema but is unpopulated. Planned: heuristic detectors for fork,
  pin/skewer, hanging piece, back-rank weakness, discovered attack, read
  off existing `move_analysis` eval data (no Stockfish re-run needed).
  Unmatched blunders tagged generic rather than force-fit.
- **Opening explorer:** NOT STARTED. Needs a new position-indexed table
  (keyed by FEN-prefix or move-sequence) -- not covered by current schema.
  Biggest single remaining schema lift.
- **Drift detection:** NOT STARTED. Per-motif blunder rate by month,
  flags flat/rising trends.
- **Dashboard:** NOT STARTED. Streamlit (player stats, CPL/accuracy,
  opening explorer, training recommendations/coaching logic) + Grafana
  (ops-only: tier-2 progress, ingestion health, DB size).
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
- Postgres (dedicated instance, not shared with Immich)
- python-chess + Stockfish
- Dashboard behind existing Traefik setup

## License

MIT (see LICENSE).
