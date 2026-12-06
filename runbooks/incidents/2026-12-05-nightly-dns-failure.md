# 2026-12-05: nightly ingest failed (homelab offline overnight)

## Summary
The homelab was offline overnight. The 01:30 chess-nightly run failed on DNS and ingested nothing. The cause of the outage itself was not recorded here.

## Impact
No data loss. New games were not ingested until a manual run.

## Resolution
A manual nightly run pulled 25 new games (17,532 total) and all were analyzed.

## Why a missed night is harmless
- ingest --incremental fetches the last 2 months, so the next successful run catches up.
- chess-nightly.timer has Persistent=true.

## Decisions (2026-12-06)
- No DNS wait loop added to nightly.sh: a missed night is not a problem.
- chess-nightly.service has only After=docker.service (no network-online dependency). Left as is.
- Detection: Discord failure alert and success ping added. See reference/discord-alerts.md.

## Open
- A night where nothing runs at all (box off) still sends no message. A missing-run heartbeat check is not built yet.
