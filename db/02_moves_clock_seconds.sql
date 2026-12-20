-- Added after the original schema; backfilled by ingestion/03_clock_backfill.py
ALTER TABLE moves ADD COLUMN IF NOT EXISTS clock_seconds integer;
