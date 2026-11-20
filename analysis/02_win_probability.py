"""
Win-probability and per-move accuracy model, based on the logistic curve
Lichess uses (published, open-source formula from lila's Accuracy model).

Raw centipawn eval isn't linearly related to win chance -- +300cp in an
endgame is close to a won game, +300cp in a wild middlegame is not. This
sigmoid maps eval -> expected win% so "largest comeback" / "biggest throw"
stats are measured in probability swing, not raw centipawns.

Perspective (confirmed): eval_cp / eval_mate in move_analysis are stored
from the MOVER's perspective (analyze_tier1.py and analyze_tier2.py both
use score.pov(board.turn) on the pre-move position). So win_percent() on a
stored value already gives the mover's win%, with no flip for Black. For
the position AFTER a move, the next row's eval is from the opponent's
side, so the mover's win% after the move is 100 - win_percent(next eval).
"""

import math


def win_percent(cp: int | None = None, mate: int | None = None) -> float:
    """
    Convert a centipawn (or mate) eval into an expected win percentage
    (0-100) for the side the eval is from.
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
    be from the perspective of the player who just moved (for the position after the move use 100 - win_percent(next row's eval)).
    """
    win_pct_loss = max(win_pct_before - win_pct_after, 0.0)
    acc = 103.1668 * math.exp(-0.04354 * win_pct_loss) - 3.1669
    return max(0.0, min(100.0, acc))


def player_win_percent(cp: int | None, mate: int | None) -> float:
    """Mover's win% from a stored eval (already mover-relative; no flip)."""
    return win_percent(cp, mate)


if __name__ == "__main__":
    # quick sanity checks
    assert abs(win_percent(0) - 50.0) < 0.01
    assert win_percent(1000) > 95
    assert win_percent(mate=5) == 100.0
    assert win_percent(mate=-3) == 0.0
    print("win_probability.py: sanity checks passed")
