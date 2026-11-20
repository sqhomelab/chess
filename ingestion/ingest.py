#!/usr/bin/env python3
import argparse
import time
import os
import requests
import chess.pgn
import psycopg2
from io import StringIO
from datetime import datetime, timezone

USERNAME = "fishmacaronisoup"
API_BASE = f"https://api.chess.com/pub/player/{USERNAME}/games"
HEADERS = {"User-Agent": "chess-analytics/1.0 (personal use, homelab)"}

def get_conn():
    return psycopg2.connect(
        host="127.0.0.1",
        port=os.environ["CHESS_DB_PORT"],
        dbname=os.environ["CHESS_DB_NAME"],
        user=os.environ["CHESS_DB_USER"],
        password=os.environ["CHESS_DB_PASSWORD"],
    )

def get_archive_months():
    r = requests.get(f"{API_BASE}/archives", headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json()["archives"]

def fetch_month(archive_url):
    for attempt in range(5):
        r = requests.get(archive_url, headers=HEADERS, timeout=30)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(5 * (attempt + 1))
            continue
        r.raise_for_status()
        return r.json().get("games", [])
    r.raise_for_status()
    return []

def insert_game_and_moves(cur, game_json):
    pgn_text = game_json.get("pgn")
    if not pgn_text:
        return False

    game = chess.pgn.read_game(StringIO(pgn_text))
    if game is None:
        return False

    headers = game.headers
    uuid = game_json["uuid"]
    played_at = datetime.fromtimestamp(game_json["end_time"], tz=timezone.utc)

    cur.execute("""
        INSERT INTO games (
            chesscom_uuid, played_at, time_class, time_control, rated,
            white_username, black_username, white_rating, black_rating,
            result, termination, eco_code, eco_name, pgn, skill_era
        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT (chesscom_uuid) DO NOTHING
        RETURNING id
    """, (
        uuid, played_at, game_json.get("time_class"), game_json.get("time_control"),
        game_json.get("rated", False),
        game_json["white"]["username"], game_json["black"]["username"],
        game_json["white"]["rating"], game_json["black"]["rating"],
        headers.get("Result", ""), headers.get("Termination"),
        headers.get("ECO"), headers.get("ECOUrl", "").split("/")[-1] if headers.get("ECOUrl") else None,
        pgn_text, "current"
    ))
    row = cur.fetchone()
    if row is None:
        return False

    game_id = row[0]
    board = game.board()
    ply = 0
    for move in game.mainline_moves():
        ply += 1
        fen_before = board.fen()
        side = "w" if board.turn else "b"
        san = board.san(move)
        uci = move.uci()
        cur.execute("""
            INSERT INTO moves (game_id, ply, move_san, move_uci, fen_before, side_to_move)
            VALUES (%s,%s,%s,%s,%s,%s)
            ON CONFLICT (game_id, ply) DO NOTHING
        """, (game_id, ply, san, uci, fen_before, side))
        board.push(move)

    return True

def run_full(conn):
    months = get_archive_months()
    print(f"Found {len(months)} monthly archives.")
    total_inserted = 0
    for month_url in months:
        games = fetch_month(month_url)
        cur = conn.cursor()
        inserted = 0
        for g in games:
            if insert_game_and_moves(cur, g):
                inserted += 1
        conn.commit()
        total_inserted += inserted
        print(f"{month_url.split('/')[-2]}-{month_url.split('/')[-1]}: {inserted}/{len(games)} new games committed")
    print(f"Full backfill done. {total_inserted} new games total.")

def run_incremental(conn):
    months = get_archive_months()
    games = []
    for url in months[-2:]:
        games += fetch_month(url)
    cur = conn.cursor()
    inserted = 0
    for g in games:
        if insert_game_and_moves(cur, g):
            inserted += 1
    conn.commit()
    print(f"Incremental run: {inserted}/{len(games)} new games committed.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--full", action="store_true")
    group.add_argument("--incremental", action="store_true")
    args = parser.parse_args()

    conn = get_conn()
    try:
        if args.full:
            run_full(conn)
        else:
            run_incremental(conn)
    finally:
        conn.close()
