"""Every tunable number of the project, in one place.

This module is plain data. It imports nothing from the engine, the AI or
pygame, so the engine, the AI, the front end and the benchmark can all read
the same settings without depending on each other.
"""

# ---------------------------------------------------------------- geometry
ROWS = 6
COLS = 7
WIN_LENGTH = 4

# ---------------------------------------------------------------- players
PLAYER_ONE = 1  # the first player to move (red)
PLAYER_TWO = 2  # the second player to move (yellow)

# ---------------------------------------------------------------- AI levels
# depth      : plies the minimax search looks ahead
# time_limit : hard cap in seconds for one move (None = no cap).
#              If the cap is hit, the best move of the last finished depth is used.
AI_LEVELS = {
    1: {"label": "Level 1 - Beginner", "depth": 1, "time_limit": None},
    2: {"label": "Level 2 - Easy", "depth": 3, "time_limit": None},
    3: {"label": "Level 3 - Hard", "depth": 5, "time_limit": None},
    4: {"label": "Level 4 - Expert", "depth": 7, "time_limit": 3.0},
}
DEFAULT_LEVEL = 2
MIN_LEVEL = min(AI_LEVELS)
MAX_LEVEL = max(AI_LEVELS)

# ---------------------------------------------------------------- evaluation
# Points for a line of n of our discs (n = 1, 2, 3). Four is a win, handled
# by the search as a terminal score, never by the heuristic.
LINE_SCORES = {1: 1, 2: 10, 3: 100}
# Points for one disc sitting in the centre column.
CENTER_BONUS = 6

# ---------------------------------------------------------------- window / UI
WINDOW_WIDTH = 900
WINDOW_HEIGHT = 790
CAPTION = "Connect Four - Minimax AI"

BOARD_MARGIN_X = 128
BOARD_TOP = 128
CELL = 92                       # one square of the 7x6 grid
DISC_RADIUS = 37
DROP_SECONDS = 0.32             # gravity-drop animation length
AI_FIRST_DELAY = 0.25           # pause before the AI's first move, in seconds

# ---------------------------------------------------------------- palette
COLOR_BG_TOP = (13, 21, 34)
COLOR_BG_BOTTOM = (23, 35, 54)
COLOR_BOARD = (26, 82, 137)
COLOR_BOARD_EDGE = (16, 55, 94)
COLOR_HOLE = (10, 16, 26)
COLOR_P1 = (222, 63, 60)        # red
COLOR_P2 = (240, 194, 27)       # yellow
COLOR_TEXT = (236, 241, 248)
COLOR_TEXT_DIM = (150, 165, 185)
COLOR_ACCENT = (255, 208, 74)
COLOR_PANEL = (24, 36, 55)
COLOR_PANEL_SELECTED = (44, 88, 140)
COLOR_WIN_RING = (255, 236, 150)

# ---------------------------------------------------------------- benchmark
BENCHMARK_GAMES = 40            # games per level against the random opponent
BENCHMARK_SEED = 2026
