#!/usr/bin/env python3
import os
import chess
import chess.pgn
import chess.engine
import psycopg2
from io import StringIO

STOCKFISH_PATH = "/usr/games/stockfish"
DEPTH = 16
TIER = 2
GAME_LIMIT = 20000

def get_conn():
    return psycopg2.connect(
        host="127.0.0.1",
        port=os.environ["CHESS_DB_PORT"],
        dbname=os.environ["CHESS_DB_NAME"],
        user=os.environ["CHESS_DB_USER"],
        password=os.environ["CHESS_DB_PASSWORD"],
    )

def get_target_games(conn):
    cur = conn.cursor()
    cur.execute("""
        SELECT g.id, g.pgn FROM games g
        WHERE EXISTS (
            SELECT 1 FROM moves m
            WHERE m.game_id = g.id
              AND NOT EXISTS (
                  SELECT 1 FROM move_analysis a
                  WHERE a.move_id = m.id AND a.tier = 2)
        )
        ORDER BY g.played_at DESC
        LIMIT %s
    """, (GAME_LIMIT,))
    return cur.fetchall()

def get_moves_for_game(conn, game_id):
    cur = conn.cursor()
    cur.execute("""
        SELECT id, ply, fen_before, move_uci
        FROM moves
        WHERE game_id = %s
        ORDER BY ply
    """, (game_id,))
    return cur.fetchall()

def already_analyzed(conn, move_id):
    cur = conn.cursor()
    cur.execute("""
        SELECT 1 FROM move_analysis WHERE move_id = %s AND tier = %s
    """, (move_id, TIER))
    return cur.fetchone() is not None

def analyze_position(engine, fen, actual_move_uci):
    board = chess.Board(fen)
    info = engine.analyse(board, chess.engine.Limit(depth=DEPTH))
    best_move = info.get("pv", [None])[0]
    score = info["score"].pov(board.turn)

    eval_cp = None
    eval_mate = None
    if score.is_mate():
        eval_mate = score.mate()
    else:
        eval_cp = score.score()

    eval_loss_cp = None
    if eval_cp is not None and best_move is not None:
        actual_move = chess.Move.from_uci(actual_move_uci)
        if actual_move != best_move:
            board_after_best = board.copy()
            board_after_best.push(best_move)
            info_best = engine.analyse(board_after_best, chess.engine.Limit(depth=DEPTH))
            best_score = info_best["score"].pov(board.turn)
            if not best_score.is_mate():
                board_after_actual = board.copy()
                board_after_actual.push(actual_move)
                info_actual = engine.analyse(board_after_actual, chess.engine.Limit(depth=DEPTH))
                actual_score = info_actual["score"].pov(board.turn)
                if not actual_score.is_mate():
                    eval_loss_cp = abs(best_score.score() - actual_score.score())

    return eval_cp, eval_mate, best_move.uci() if best_move else None, eval_loss_cp

def update_checkpoint(conn, game_id):
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO analysis_checkpoints (tier, last_game_id)
        VALUES (%s, %s)
    """, (TIER, game_id))
    conn.commit()

def main():
    conn = get_conn()
    engine = chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH)
    engine.configure({"Threads": 1, "Hash": 128})

    games = get_target_games(conn)
    print(f"Analyzing {len(games)} games at tier {TIER}, depth {DEPTH}.")

    for i, (game_id, pgn_text) in enumerate(games, 1):
        moves = get_moves_for_game(conn, game_id)
        cur = conn.cursor()
        analyzed_count = 0

        for move_id, ply, fen_before, move_uci in moves:
            if already_analyzed(conn, move_id):
                continue

            eval_cp, eval_mate, best_move_uci, eval_loss_cp = analyze_position(engine, fen_before, move_uci)

            cur.execute("""
                INSERT INTO move_analysis (move_id, tier, depth, eval_cp, eval_mate, best_move_uci, eval_loss_cp)
                VALUES (%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (move_id, tier) DO NOTHING
            """, (move_id, TIER, DEPTH, eval_cp, eval_mate, best_move_uci, eval_loss_cp))
            analyzed_count += 1

        conn.commit()
        update_checkpoint(conn, game_id)
        print(f"[{i}/{len(games)}] game_id={game_id}: {analyzed_count} positions analyzed")

    engine.quit()
    conn.close()
    print("Tier-1 analysis complete.")

if __name__ == "__main__":
    main()
