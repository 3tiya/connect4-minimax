"""The rule set, in one place, shared by the human and the AI.

Only geometry and constants live here: the shape of the board, the geometry
of every line of four, and the small helpers that convert between a
(row, column) pair and a flat index. No pygame, no AI.
"""

import config

ROWS = config.ROWS
COLS = config.COLS
WIN_LENGTH = config.WIN_LENGTH

EMPTY = 0
PLAYER_ONE = config.PLAYER_ONE
PLAYER_TWO = config.PLAYER_TWO

COLUMN_LETTERS = "ABCDEFG"
# Centre-first column order: the strongest moves are tried first.
CENTER_FIRST = (3, 2, 4, 1, 5, 0, 6)

# The four directions a line can run in: horizontal, vertical, and both
# diagonals.
DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))


def other(player):
    """Return the opponent of `player`."""
    return PLAYER_TWO if player == PLAYER_ONE else PLAYER_ONE


def index(row, col):
    """Flat index of a cell. Row 0 is the bottom row."""
    return row * COLS + col


def row_of(i):
    return i // COLS


def col_of(i):
    return i % COLS


def _build_windows():
    """Every group of four cells in a straight line, computed once."""
    windows = []
    for r in range(ROWS):
        for c in range(COLS):
            for dr, dc in DIRECTIONS:
                coords = [(r + dr * k, c + dc * k) for k in range(WIN_LENGTH)]
                if all(0 <= rr < ROWS and 0 <= cc < COLS for rr, cc in coords):
                    windows.append(tuple(index(rr, cc) for rr, cc in coords))
    return tuple(windows)


# All 69 lines of four on a 7x6 board (24 horizontal, 21 vertical,
# 12 + 12 diagonal).
WINDOWS = _build_windows()


def column_name(col):
    return COLUMN_LETTERS[col]
