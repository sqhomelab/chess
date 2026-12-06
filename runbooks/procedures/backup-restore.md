# Backup and restore (chess-db)

## How it works
- Unit: chess-db-backup.service, triggered by chess-db-backup.timer at 04:30 AST.
- Script: /opt/stacks/chess-db/backup/backup.sh (reference copy in deploy/chess-db-backup/).
- It takes a pg_dump of the chess-db database (about 50 MiB) and stores it with restic.
- Repo: b2:chess-analysis:/restic (Backblaze B2).
- Rewritten 2026-11-21: waits for pg_isready (fixes a boot race), cleans up on exit, and prunes with forget --group-by host,tags.
- Success and failure post to Discord (reference/discord-alerts.md).

## Retention
- keep-daily 7, keep-weekly 4. After the 2026-12-05 prune, 9 snapshots remained.
- Pre-change rollback points are taken before risky work (example: the 2026-12-05 21:07 snapshot before the tier merge).

## Restore test (what was verified)
- 2026-12-04 snapshot restored and compared with the live DB: 17,507 games and 1,212,334 moves matched.
- Exact commands were not recorded. Next time, write them here.

## Restore outline (verify against backup.sh before relying on it)
1. Load the restic credentials the same way backup.sh does (check the script for the env file).
2. List snapshots: restic -r b2:chess-analysis:/restic snapshots
3. Restore the dump from a chosen snapshot into a scratch directory.
4. Load it into a NEW scratch container or database, never over the live one.
5. Compare row counts (games, moves) with the live DB before trusting it.

## Rules
- Restore from the logical dump, never by copying the data directory (alpine vs Debian collation differences).
- Take a fresh backup before any prune or schema surgery.
