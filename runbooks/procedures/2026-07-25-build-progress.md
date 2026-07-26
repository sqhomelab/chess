# 2026-07-25 (night) - Build progress update

## Status: actively building (was "planning complete, build not started")

## Decisions log (continued)

- **2026-07-25** - Schema built and ingestion run: `games`, `moves`,
  `move_analysis`, `blunder_motifs`, `analysis_checkpoints` tables +
  `opening_stats` view. 16,391 games / 1,129,833 moves pulled from
  chess.com and stored, including full raw PGN per game (`games.pgn`).
- **2026-07-25** - Tier 1 Stockfish baseline (500 games) run in tmux
  session `0` on homelab. Survived a power-cut and an asyncio crash
  earlier in the project with zero data loss, via WAL recovery +
  `analysis_checkpoints`.
- **2026-07-25** - `opening_stats` view rewritten for color-split
  (white/black separately, not blended). Postgres disallows mid-column
  `CREATE OR REPLACE VIEW`; required `DROP VIEW` + recreate instead.
  Verified live: e.g. Scotch Game shows 41.7% win rate as Black
  specifically, vs. a blended average previously. `other`/unmatched
  result bucket confirmed at 0 across all 16,391 games.
- **2026-07-25** - Clock-time backfill: discovered `games.pgn` already
  stores full raw PGN, so no chess.com re-fetch is needed for anything
  parseable from PGN. Confirmed chess.com's PGN for this account
  includes `%clk` annotations at decimal-second precision. Added
  `moves.clock_seconds` (nullable, additive `ALTER`). Backfill script
  (`ingestion/03_clock_backfill.py`) reads `games.pgn` directly via
  python-chess, parses `%clk`, updates `moves` by `(game_id, ply)` --
  does not touch `move_analysis`/`blunder_motifs`, zero cascade risk.
- **2026-07-25** - Win-probability model built
  (`analysis/02_win_probability.py`), based on Lichess's published
  logistic formula (`win_percent` sigmoid + `move_accuracy` formula).
  Confirmed against `analyze_tier1.py` (`score = info["score"].pov(board.turn)`)
  that `eval_cp` is stored **side-to-move-relative**, not White-relative
  -- module corrected accordingly; `white_relative_win_percent()` added
  as the flip-to-common-axis helper needed for cross-game comeback/throw
  charts.
- **2026-07-25** - Dashboard architecture decided: PostgreSQL (existing)
  + Python ETL (python-chess, pandas/polars, SQLAlchemy/psycopg) +
  Streamlit (primary app -- player stats, CPL/accuracy, opening explorer,
  training recommendations) + Grafana (ops-only -- tier-2 progress,
  ingestion health, DB size). Grafana explicitly NOT used for the
  coaching/exploration layer since it can't hold custom recommendation
  logic well.
- **2026-07-25** - Full metric wishlist scoped (win/draw/loss%, rating
  trend/volatility/peak, CPL/accuracy/blunder-mistake-inaccuracy buckets,
  opening win rates, eval-swing/comeback/throw stats, opening explorer,
  automatic pattern detection like "lose 68% to the Sicilian Dragon",
  engine accuracy%). ML prediction ideas explicitly shelved as premature.
- **2026-07-25** - Git housekeeping: discovered the actual repo clone
  lives at `/home/xlt/chess-analytics` (separate from the runtime
  directory `/opt/stacks/chess-db`, which holds the live `.env`, venv,
  and running tmux sessions). Repo previously had no code committed (only
  README/LICENSE/runbooks). Committed `schema.sql`, `ingest.py`,
  `analyze_tier1.py`, `db/01_opening_stats_view.sql`,
  `analysis/02_win_probability.py`, `ingestion/03_clock_backfill.py`
  (commit `18a51c9`). `.gitignore` already correctly excludes `.env`/`venv`.

## Open items / fast-follows (updated)

- [x] ~~Check chess.com API for per-game rating~~ -- resolved, `games`
      table has `white_rating`/`black_rating` populated for all games.
- [ ] Confirm license terms on any lichess-org data pulled in -- **still
      open, but scope reduced**: opening stats currently use chess.com's
      own `eco_code`/`eco_name`, not a separate lichess-org ECO mapping.
      Only relevant if/when deeper variation-level opening data
      (Sicilian vs. Sicilian Dragon granularity) gets pulled in for the
      opening explorer.
- [ ] Size actual Stockfish depth-18 per-position time on homelab
      hardware -- tier-1 throughput observed at ~24.9 games/hour; worth
      converting to per-position time once tier-1 fully completes, to
      sanity-check the tier-2 1-3 week estimate.
- [ ] Decide dashboard exposure: LAN-only vs. external via Cloudflare
      tunnel -- still undecided.
- [ ] Confirm whether Immich ML is fully paused or just concurrency-
      limited during the Stockfish run (README currently says "paused",
      needs verifying against actual current Immich config).

## Next steps (updated)

- [x] ~~Postgres container + schema~~ -- done.
- [x] ~~Ingestion script against chess.com public API~~ -- done, 16,391
      games ingested.
- [x] ~~Tier 1 shallow analysis pass~~ -- ~complete (500/500 as of
      2026-07-25 night).
- [ ] Re-enable chess-analytics B2 backup timer once tier-1 completes
      (currently suspended to avoid mid-write snapshots).
- [ ] Confirm clock backfill full-history completion + coverage rate
      (games with `%clk` found vs. not).
- [ ] Kick off tier-2 (full 16,391-game Stockfish pass).
- [ ] Motif classifier v1 -- design taxonomy, build against existing
      tier-1 `move_analysis` rows (no Stockfish re-run needed).
- [ ] Opening-explorer position-indexed schema + variation-depth lookup.
- [ ] Streamlit app scaffold.
- [ ] Grafana ops panels (tier-2 progress, ingestion health, DB size).
