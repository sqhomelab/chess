"""
Win-probability and per-move accuracy model, based on the logistic curve
Lichess uses (published, open-source formula from lila's Accuracy model).

Raw centipawn eval isn't linearly related to win chance -- +300cp in an
endgame is close to a won game, +300cp in a wild middlegame is not. This
sigmoid maps eval -> expected win% so "largest comeback" / "biggest throw"
stats are measured in probability swing, not raw centipawns.

IMPORTANT -- perspective, unresolved:
This assumes eval_cp in move_analysis is stored from WHITE's perspective
(positive = good for White), which is Stockfish's default UCI convention
if the engine wrapper doesn't flip it for Black to move. NEEDS CONFIRMING
against analyze_tier1.py before this is trusted -- if eval_cp is instead
stored from the side-to-move's perspective, every win_percent() call below
needs the sign flipped when side_to_move == 'b'. Getting this wrong will
silently invert every comeback/throw stat without erroring.
"""

import math


def win_percent(cp: int | None = None, mate: int | None = None) -> float:
    """
    Convert a centipawn (or mate) eval, from White's perspective, into an
    expected win percentage for White (0-100).
    """
    if mate is not None:
        return 100.0 if mate > 0 else 0.0
    if cp is None:
        raise ValueError("Must provide either cp or mate")
    cp = max(min(cp, 1000), -1000)  # clamp, matches Lichess's own practice
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def move_accuracy(win_pct_before: float, win_pct_after: float) -> float:
    """
    Lichess's per-move accuracy % formula. Both win_pct values must already
    be from the perspective of the player who just moved (i.e. flip to
    (100 - white_win_pct) first if the mover is Black).
    """
    win_pct_loss = max(win_pct_before - win_pct_after, 0.0)
    acc = 103.1668 * math.exp(-0.04354 * win_pct_loss) - 3.1669
    return max(0.0, min(100.0, acc))


def player_win_percent(cp: int, mate: int | None, side_to_move: str) -> float:
    """
    Convenience wrapper: returns win% from the mover's own perspective,
    given eval_cp/eval_mate stored White-relative and side_to_move ('w'/'b').
    Only correct if the perspective assumption above holds -- verify first.
    """
    wp_white = win_percent(cp, mate)
    return wp_white if side_to_move == "w" else 100.0 - wp_white


if __name__ == "__main__":
    # quick sanity checks
    assert abs(win_percent(0) - 50.0) < 0.01
    assert win_percent(1000) > 95
    assert win_percent(mate=5) == 100.0
    assert win_percent(mate=-3) == 0.0
    print("win_probability.py: sanity checks passed")
