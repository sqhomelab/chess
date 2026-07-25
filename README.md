# chess-analytics

Personal chess.com game analysis system. Pulls full game history, runs
Stockfish analysis in two tiers, tags common blunder motifs, tracks opening
performance, and flags whether specific mistakes are recurring over time.
Dashboard served behind Traefik on homelab.

**Status:** planning complete, build not yet started. See
`runbooks/procedures/` for the running log as this gets built out.

## Scope (v1)

- **Ingestion:** pull full chess.com history via the public API, store in
  Postgres (separate instance from Immich, same host).
- **Tier 1 analysis:** shallow Stockfish pass on the most recent 100-500
  games for a fast baseline.
- **Tier 2 analysis:** deep, depth-capped, checkpointed Stockfish pass
  across full history, run as a background job. Immich ML paused for the
  duration on a 2015 quad-core homelab box; expected to take 1-3 weeks
  continuous.
- **Opening stats:** ECO-code aggregation (using lichess-org/chess-openings
  data), gated on N>=30 games before surfacing any lesson suggestion.
- **Motif detection:** heuristic detectors for fork, pin/skewer, hanging
  piece, back-rank weakness, discovered attack. Unmatched blunders tagged
  generic rather than force-fit. Naming loosely follows Lichess's puzzle
  theme vocabulary.
- **Drift detection:** per-motif blunder rate by month, flags flat/rising
  trends (i.e. not learning from a specific mistake type).
- **Data retention:** full history ingested and kept; games are tagged with
  a `skill_era` field (date-threshold based initially, possibly rating-band
  based if per-game rating is available from the API) so the dashboard can
  filter early beginner-era games in/out rather than deleting them.

## Explicitly out of scope (v1)

- Puzzle export/generation - suggestions only (motif + lesson type), no
  puzzle file output.
- auxlab / GCP - dropped due to free-tier CPU/egress constraints, homelab
  only.
- Redis - not justified at this scale; job status tracked in a Postgres
  table instead.

## Stack

- Python (venv + pip)
- Postgres (dedicated instance, not shared with Immich)
- python-chess + Stockfish
- Dashboard behind existing Traefik setup

## License

MIT (see LICENSE).
