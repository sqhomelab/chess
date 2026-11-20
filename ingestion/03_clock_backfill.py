"""
Backfills moves.clock_seconds from the PGN already stored in games.pgn.
No chess.com API calls -- the raw PGN is already in your database.

Run from the venv that already has python-chess and psycopg2 installed
(should be /opt/stacks/chess-db/venv, same one ingest.py uses):

    cd /opt/stacks/chess-db
    source .env
    ./venv/bin/python 03_clock_backfill.py

BEFORE RUNNING -- two things need confirming, both cheap to check:

1. Does chess.com's PGN for this account actually include %clk annotations?
   One quick check:
       docker exec -it chess-db psql -U $CHESS_DB_USER -d $CHESS_DB_NAME \\
         -c "SELECT pgn FROM games ORDER BY id DESC LIMIT 1;"
   Look for "[%clk 0:04:58]"-style tokens in the move comments. If none of
   your games are "rated" bullet/blitz/rapid with clocks shown, or if
   chess.com stopped embedding %clk at some point in your history, this
   script will just report 0 clocks found for those games and move on --
   it won't error, but you'd want to know the real coverage rate.

2. What's the DB password env var actually called? This script reads
   CHESS_DB_PASSWORD by default -- confirm that matches your .env
   (run `grep -i pass .env` in /opt/stacks/chess-db if unsure) and edit
   the DB_PASSWORD line below if the var name differs.
"""

import os
import re
import sys
from io import StringIO

import chess.pgn
import psycopg2

DB_USER = os.environ["CHESS_DB_USER"]
DB_NAME = os.environ["CHESS_DB_NAME"]
DB_HOST = os.environ.get("CHESS_DB_HOST", "localhost")
DB_PORT = os.environ.get("CHESS_DB_PORT", "5433")
DB_PASSWORD = os.environ.get("CHESS_DB_PASSWORD")  # <-- confirm this var name against .env

CLK_RE = re.compile(r"\[%clk\s+(\d+):(\d{2}):(\d{2}(?:\.\d+)?)\]")

COMMIT_EVERY = 500


def parse_clock_seconds(comment: str | None) -> float | None:
    if not comment:
        return None
    m = CLK_RE.search(comment)
    if not m:
        return None
    h, mm, ss = m.groups()
    return int(h) * 3600 + int(mm) * 60 + float(ss)


def backfill():
    if not DB_PASSWORD:
        print("ERROR: CHESS_DB_PASSWORD not set. Check .env variable name (see docstring).")
        sys.exit(1)

    conn = psycopg2.connect(
        dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD, host=DB_HOST, port=DB_PORT
    )
    conn.autocommit = False
    cur = conn.cursor()

    cur.execute("SELECT id, pgn FROM games g WHERE EXISTS (SELECT 1 FROM moves m WHERE m.game_id = g.id AND m.clock_seconds IS NULL) ORDER BY id")
    games = cur.fetchall()
    total = len(games)
    print(f"Loaded {total} games from database.")

    games_updated = 0
    games_no_clock = 0
    games_unparseable = 0
    total_moves_updated = 0

    for i, (game_id, pgn_text) in enumerate(games, start=1):
        game = chess.pgn.read_game(StringIO(pgn_text))
        if game is None:
            games_unparseable += 1
            print(f"WARN: could not parse PGN for game_id={game_id}")
            continue

        node = game
        ply = 0
        updates = []
        while node.variations:
            node = node.variations[0]
            ply += 1
            clk = parse_clock_seconds(node.comment)
            if clk is not None:
                updates.append((clk, game_id, ply))

        if not updates:
            games_no_clock += 1
            continue

        cur.executemany(
            "UPDATE moves SET clock_seconds = %s WHERE game_id = %s AND ply = %s",
            updates,
        )
        games_updated += 1
        total_moves_updated += len(updates)

        if i % COMMIT_EVERY == 0:
            conn.commit()
            print(f"  ... {i}/{total} games processed, {games_updated} updated so far")

    conn.commit()
    cur.close()
    conn.close()

    print("\nDone.")
    print(f"  Games with clock data backfilled: {games_updated}")
    print(f"  Games with no %clk data found:    {games_no_clock}")
    print(f"  Games that failed to parse:       {games_unparseable}")
    print(f"  Total moves.clock_seconds set:    {total_moves_updated}")

    if games_updated == 0:
        print("\nNOTE: zero games got clock data. This likely means chess.com's PGN")
        print("export for this account doesn't include %clk annotations -- worth")
        print("checking one raw PGN manually before assuming the script is broken.")


if __name__ == "__main__":
    backfill()
