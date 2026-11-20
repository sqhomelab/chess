#!/usr/bin/env python3
"""
04_motif_classifier.py

Motif classifier v1 for chess-analytics.

Reads existing move_analysis rows (no Stockfish re-run) and tags blunders/
mistakes with a coarse motif label, written to blunder_motifs.

Design notes / open questions (see chat):
- eval_loss_cp is the primary, unambiguous signal (computed delta caused by
  the played move). eval_mate's exact reference frame (post-move position vs
  best-line) is NOT confirmed, so it's used only as a secondary/soft signal
  for missed_mate, not as the sole determinant. Revisit once confirmed.
- hanging_piece detection uses a lightweight SEE-style check (not a full
  static exchange evaluator): after the played move, does the opponent have
  a capture on a piece that is (a) undefended or (b) defended fewer times
  than it's attacked, that wasn't available/as-severe after best_move?
  This is a heuristic, not exhaustive tactical analysis (no forks/pins/
  skewers in v1 — those need real attack-pattern recognition, deliberately
  deferred to v2).

Usage:
    source /opt/stacks/chess-db/.env && set -a && source .env && set +a
    python3 04_motif_classifier.py --tier 1

Run inside tmux. Idempotent-ish: clears existing motifs for the given tier
before reinserting (see DELETE below) so re-runs after logic changes don't
duplicate rows.
"""

import argparse
import os
import sys

import chess
import psycopg2
import psycopg2.extras

# --- Thresholds (v1, adjust as needed) ---
BLUNDER_CP = 100
MISTAKE_CP = 50
INACCURACY_CP = 20
TIME_PRESSURE_SECONDS = 30
OPENING_PLY_CUTOFF = 24  # 12 full moves
MISSED_WIN_SWING_CP = 300

MOTIF_CONF = {
    "hanging_piece": 0.7,
    "missed_mate": 0.6,  # soft — eval_mate semantics unconfirmed
    "fork": 0.7,
}

# NOTE: opening_blunder / time_pressure_blunder / missed_win were removed —
# they were WHERE-clause filters on existing columns (ply, clock_seconds,
# eval_loss_cp) dressed up as motifs, not actual tactical-pattern
# classification. Query move_analysis/moves directly for those instead of
# joining through blunder_motifs. This table is now reserved for genuine
# "what kind of mistake was this" classification.


def get_conn():
    return psycopg2.connect(
        host=os.environ.get("CHESS_DB_HOST", "localhost"),
        port=os.environ["CHESS_DB_PORT"],
        dbname=os.environ["CHESS_DB_NAME"],
        user=os.environ["CHESS_DB_USER"],
        password=os.environ["CHESS_DB_PASSWORD"],
    )


def severity_bucket(eval_loss_cp):
    if eval_loss_cp is None:
        return None
    if eval_loss_cp >= BLUNDER_CP:
        return "blunder"
    if eval_loss_cp >= MISTAKE_CP:
        return "mistake"
    if eval_loss_cp >= INACCURACY_CP:
        return "inaccuracy"
    return None


def detect_hanging_piece(board_before, played_uci, best_uci):
    """Heuristic: after playing `played_uci`, is there an opponent capture
    on an undefended (or under-defended) piece that wasn't there, or wasn't
    as severe, after `best_uci`? Returns True/False."""

    def worst_hanging_value_after(move_uci):
        try:
            move = chess.Move.from_uci(move_uci)
            if move not in board_before.legal_moves:
                return 0
        except (ValueError, AssertionError):
            return 0
        b = board_before.copy()
        b.push(move)
        opp = b.turn  # side to move now = opponent of the mover
        worst = 0
        for square in chess.SQUARES:
            piece = b.piece_at(square)
            if piece is None or piece.color != (not opp):
                continue
            attackers = b.attackers(opp, square)
            if not attackers:
                continue
            defenders = b.attackers(not opp, square)
            if len(attackers) > len(defenders):
                worst = max(worst, PIECE_VALUES.get(piece.piece_type, 0))
        return worst

    played_hang = worst_hanging_value_after(played_uci)
    best_hang = worst_hanging_value_after(best_uci) if best_uci else 0
    return played_hang >= 300 and played_hang > best_hang


PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 300,
    chess.BISHOP: 300,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}


def detect_fork(board_before, played_uci, opponent_reply_uci):
    """After the blundering move, does the opponent's engine-best reply
    (pulled from the ply+1 analysis row's best_move_uci) attack two or more
    valuable enemy pieces from a single piece? Minor-piece-and-up only —
    pawn forks on two pawns aren't interesting enough to flag."""
    if not opponent_reply_uci:
        return False
    try:
        played_move = chess.Move.from_uci(played_uci)
        if played_move not in board_before.legal_moves:
            return False
    except (ValueError, AssertionError):
        return False

    b = board_before.copy()
    b.push(played_move)

    try:
        reply = chess.Move.from_uci(opponent_reply_uci)
        if reply not in b.legal_moves:
            return False
    except (ValueError, AssertionError):
        return False

    mover_color = b.turn  # side making the fork
    b.push(reply)

    attacked = b.attacks(reply.to_square)
    hit_count = 0
    for sq in attacked:
        piece = b.piece_at(sq)
        if piece is None or piece.color == mover_color:
            continue
        if PIECE_VALUES.get(piece.piece_type, 0) >= PIECE_VALUES[chess.KNIGHT]:
            hit_count += 1

    return hit_count >= 2


def classify_row(row, opponent_reply_lookup):
    """row: dict with fen_before, move_uci, best_move_uci, eval_cp,
    eval_mate, eval_loss_cp, ply, clock_seconds, game_id. Returns list of
    motif strings. opponent_reply_lookup: dict of (game_id, ply+1) ->
    best_move_uci, used to check for forks in the opponent's best reply."""
    motifs = []
    bucket = severity_bucket(row["eval_loss_cp"])
    if bucket is None:
        return motifs

    try:
        board = chess.Board(row["fen_before"])
    except ValueError:
        return motifs

    played_uci = row["move_uci"]
    best_uci = row["best_move_uci"]

    # missed_mate (soft signal — see module docstring)
    if row["eval_mate"] is None and bucket == "blunder" and best_uci and played_uci != best_uci:
        # can't confirm from eval_mate alone reliably; skip unless later confirmed
        pass

    # hanging_piece
    if bucket in ("blunder", "mistake") and best_uci and played_uci != best_uci:
        try:
            if detect_hanging_piece(board, played_uci, best_uci):
                motifs.append("hanging_piece")
        except Exception:
            pass  # don't let one bad position kill the run

    # fork — needs the opponent's engine-best reply, looked up by (game_id, ply+1)
    if bucket in ("blunder", "mistake"):
        opp_reply = opponent_reply_lookup.get((row["game_id"], row["ply"] + 1))
        try:
            if detect_fork(board, played_uci, opp_reply):
                motifs.append("fork")
        except Exception:
            pass

    return motifs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tier", type=int, default=1)
    parser.add_argument("--limit", type=int, default=None, help="cap rows processed, for testing")
    args = parser.parse_args()

    conn = get_conn()
    conn.autocommit = False
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    print(f"Clearing existing motifs for tier {args.tier}...")
    cur.execute(
        """
        DELETE FROM blunder_motifs
        WHERE move_analysis_id IN (
            SELECT id FROM move_analysis WHERE tier = %s
        )
        """,
        (args.tier,),
    )

    print("Building opponent-reply lookup (game_id, ply) -> best_move_uci for fork detection...")
    cur.execute(
        """
        SELECT m.game_id, m.ply, ma.best_move_uci
        FROM move_analysis ma
        JOIN moves m ON m.id = ma.move_id
        WHERE ma.tier = %s AND ma.best_move_uci IS NOT NULL
        """,
        (args.tier,),
    )
    opponent_reply_lookup = {(r["game_id"], r["ply"]): r["best_move_uci"] for r in cur}
    print(f"  lookup built, {len(opponent_reply_lookup)} entries")

    query = """
        SELECT ma.id AS move_analysis_id, ma.eval_cp, ma.eval_mate, ma.eval_loss_cp,
               ma.best_move_uci, m.fen_before, m.move_uci, m.ply, m.clock_seconds, m.game_id
        FROM move_analysis ma
        JOIN moves m ON m.id = ma.move_id
        WHERE ma.tier = %s AND ma.eval_loss_cp >= %s
        ORDER BY ma.id
    """
    params = [args.tier, INACCURACY_CP]
    if args.limit:
        query += " LIMIT %s"
        params.append(args.limit)

    cur.execute(query, params)

    total = 0
    tagged = 0
    insert_rows = []

    for row in cur:
        total += 1
        motifs = classify_row(row, opponent_reply_lookup)
        for motif in motifs:
            insert_rows.append((row["move_analysis_id"], motif, MOTIF_CONF[motif]))
        if motifs:
            tagged += 1
        if total % 5000 == 0:
            print(f"  processed {total}, tagged {tagged}, motif rows so far {len(insert_rows)}")

    if insert_rows:
        psycopg2.extras.execute_values(
            cur,
            "INSERT INTO blunder_motifs (move_analysis_id, motif, confidence) VALUES %s",
            insert_rows,
        )

    conn.commit()
    print(f"Done. Rows scanned: {total}, rows tagged: {tagged}, motif rows inserted: {len(insert_rows)}")
    cur.close()
    conn.close()


if __name__ == "__main__":
    sys.exit(main())
