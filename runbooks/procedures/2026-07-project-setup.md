# 2026-07 Project Setup

## Status: planning complete, build not started

## Decisions log

- **2026-07-25** - Repo initialized. New standalone repo, MIT license.
- **2026-07-25** - auxlab (GCP free-tier e2-micro) ruled out for compute:
  burstable/throttled CPU unsuitable for sustained Stockfish analysis;
  egress costs a secondary concern. Homelab only.
- **2026-07-25** - Postgres over SQLite: concurrent tier-2 worker writes
  over a multi-week run make SQLite's single-writer lock a real problem.
  Dedicated Postgres instance, not shared with Immich (separate container,
  same host, isolated failure domain / connections / backup semantics).
- **2026-07-25** - Redis rejected: no caching need at this scale; job
  coordination handled via a plain `analysis_jobs` status table in
  Postgres instead.
- **2026-07-25** - Two-tier analysis: shallow baseline pass (last 100-500
  games) for fast dashboard value, deep depth-capped checkpointed pass for
  full history in the background. Depth-capped rather than time-capped to
  keep per-position cost bounded. Checkpointed writes so multi-week runs
  survive interruption without re-analysis.
- **2026-07-25** - Homelab hardware: quad-core, 2015, spinning rust.
  Estimated tier-2 runtime for 15k+ games: 1-3 weeks continuous. Immich ML
  paused for the duration, not permanently deprioritized.
- **2026-07-25** - Motif detection: 5 heuristic detectors only (fork,
  pin/skewer, hanging piece, back-rank, discovered attack). No
  exhaustive taxonomy attempt in v1 - unmatched blunders get a generic
  tag rather than a forced/incorrect classification.
- **2026-07-25** - Opening stats gated on N>=30 games per opening/color
  before surfacing a lesson recommendation, to avoid small-sample noise.
- **2026-07-25** - First 6 months of games (beginner era) kept, not
  deleted. Tagged via `skill_era` field so dashboard can filter in/out.
  Date-threshold initially; revisit with rating-band cutoff if chess.com
  API exposes per-game rating.
- **2026-07-25** - Borrowing from lichess-org (data/vocab, not code):
  chess-openings ECO mapping, puzzle theme naming conventions, and
  mistake/blunder eval-delta thresholds. License of source repos to be
  checked before use given this repo is public.

## Open items / fast-follows

- [ ] Confirm license terms on any lichess-org data pulled in
- [ ] Check chess.com API for per-game rating (affects skill_era design)
- [ ] Size actual Stockfish depth-18 per-position time on homelab hardware
      once running, to sanity-check the 1-3 week tier-2 estimate
- [ ] Decide dashboard exposure: LAN-only vs external via Cloudflare tunnel

## Next steps

- [ ] Postgres container + schema (games, moves, evals, analysis_jobs)
- [ ] Ingestion script against chess.com public API
- [ ] Tier 1 shallow analysis pass
