"""Evaluation maths and mistake labels. Pure Python, no Qt.

All scores are from White's point of view.
"""
from __future__ import annotations

import math


def win_chance(cp: int | None, mate: int | None) -> float:
    """Win chance for White in -1..1 from a centipawn and/or mate score."""
    if mate is not None:
        return 1.0 if mate > 0 else -1.0
    if cp is None:
        return 0.0
    cp = max(-1000, min(1000, cp))
    return 2.0 / (1.0 + math.exp(-0.00368208 * cp)) - 1.0


def label(before: float, after: float, white_moved: bool) -> str:
    """Mistake label for the side that just moved, given win chances."""
    loss = before - after if white_moved else after - before
    if loss >= 0.3:
        return "blunder"
    if loss >= 0.2:
        return "mistake"
    if loss >= 0.1:
        return "inaccuracy"
    return ""


def format_score(cp: int | None, mate: int | None) -> str:
    """Human score string: "+0.35", "-1.20", "0.00", "M3", "-M2"."""
    if mate is not None:
        return f"M{abs(mate)}" if mate > 0 else f"-M{abs(mate)}"
    if not cp:
        return "0.00"
    return f"{cp / 100:+.2f}"
