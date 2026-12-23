"""Heuristic evaluation of a position (Track 1).

The score is a zero-sum number: positive means the position favours the
player we are evaluating for, negative means it favours the opponent.

Scoring, exactly as the proposal describes it:

  * a line of 1 disc is worth 1 point, 2 discs 10, 3 discs 100
    (four is a win, so the search scores it as terminal and never asks the
    heuristic about it);
  * each line is weighted by how open it is - how many of its empty cells can
    still be filled, i.e. the cell is empty and the cell below it is already
    occupied (or it is on the bottom row). A line whose remaining cells are
    all blocked is dead and scores nothing;
  * a disc in the centre column earns a positional bonus.

Both sides are scored with the same rules and subtracted, which keeps the
evaluation zero-sum and therefore safe inside minimax.
"""

import config
from game import rules

LINE_SCORES = config.LINE_SCORES
CENTER_BONUS = config.CENTER_BONUS
CENTER_COL = rules.COLS // 2


def _side_score(board, player):
    """Points for `player` alone."""
    cells = board.cells
    total = 0

    for window in rules.WINDOWS:
        own = 0
        playable = 0
        blocked = False
        for i in window:
            value = cells[i]
            if value == player:
                own += 1
            elif value != rules.EMPTY:
                blocked = True
                break
            else:
                # Is this empty cell still reachable? A cell is playable when
                # it sits on the bottom row or the cell under it is filled.
                if i < rules.COLS or cells[i - rules.COLS] != rules.EMPTY:
                    playable += 1
        if blocked or own == 0 or playable == 0:
            continue
        total += LINE_SCORES[own] * playable

    for row in range(rules.ROWS):
        if cells[rules.index(row, CENTER_COL)] == player:
            total += CENTER_BONUS

    return total


def evaluate(board, player):
    """Score `board` from `player`'s point of view."""
    return _side_score(board, player) - _side_score(board, rules.other(player))


def explain(board, player):
    """Small dict for the README / debugging: the two halves of the score."""
    mine = _side_score(board, player)
    theirs = _side_score(board, rules.other(player))
    return {"player": player, "mine": mine, "opponent": theirs, "total": mine - theirs}
