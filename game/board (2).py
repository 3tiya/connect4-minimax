"""The game engine: board state, legal moves, gravity, win and draw detection.

The engine knows nothing about the AI and nothing about pygame. A Board is
immutable: `drop()` returns a new Board, so the AI can explore a line of play
without ever mutating the real game. That is also why a whole search tree can
share one position safely.
"""

from . import rules
from .rules import COLS, EMPTY, ROWS, WIN_LENGTH


class IllegalMove(Exception):
    """Raised when a move breaks the rules (full column, or game already over)."""


class Board:
    """A 7x6 Connect Four position.

    Attributes
    ----------
    cells : tuple of 42 ints
        Flat board, index = row * COLS + col, row 0 is the bottom row.
        EMPTY (0), PLAYER_ONE (1) or PLAYER_TWO (2).
    heights : tuple of 7 ints
        How many discs are already stacked in each column, which is also the
        row the next disc of that column will land on.
    current_player : int
        The player to move.
    last_move : int or None
        Flat index of the disc played to reach this position.
    winner_player : int or None
        Set as soon as a move completes a line of four.
    winning_line : tuple of 4 ints or None
        The four cells of the winning line, for highlighting.
    """

    __slots__ = ("cells", "heights", "current_player", "last_move",
                 "winner_player", "winning_line")

    def __init__(self, cells=None, heights=None, current_player=rules.PLAYER_ONE,
                 last_move=None, winner_player=None, winning_line=None):
        self.cells = cells if cells is not None else (EMPTY,) * (ROWS * COLS)
        self.heights = heights if heights is not None else (0,) * COLS
        self.current_player = current_player
        self.last_move = last_move
        self.winner_player = winner_player
        self.winning_line = winning_line

    # ------------------------------------------------------------ creation
    @classmethod
    def new(cls):
        """An empty board with player one to move."""
        return cls()

    @classmethod
    def from_rows(cls, rows, current_player=rules.PLAYER_ONE):
        """Build a position from text, top row first.

        'X' is player one, 'O' is player two, anything else is empty. Used by
        the tests and by the screenshot script to set up exact positions.
        """
        if len(rows) != ROWS:
            raise ValueError("need %d rows" % ROWS)
        cells = [EMPTY] * (ROWS * COLS)
        heights = [0] * COLS
        for r, line in enumerate(rows):
            line = line.strip()
            if len(line) != COLS:
                raise ValueError("row %r must be %d characters" % (line, COLS))
            board_row = ROWS - 1 - r  # rows are given top first
            for c, ch in enumerate(line):
                if ch in "Xx1":
                    player = rules.PLAYER_ONE
                elif ch in "Oo2":
                    player = rules.PLAYER_TWO
                else:
                    continue
                cells[rules.index(board_row, c)] = player
                heights[c] = max(heights[c], board_row + 1)
        board = cls(tuple(cells), tuple(heights), current_player)
        board.winner_player, board.winning_line = board.find_winner()
        return board

    def find_winner(self):
        """Scan every line of four. Returns (player, cells) or (None, None).

        `drop()` finds wins through the disc just played; this is the slower
        whole-board scan used for positions built from text.
        """
        for window in rules.WINDOWS:
            first = self.cells[window[0]]
            if first != EMPTY and all(self.cells[i] == first for i in window):
                return first, tuple(window)
        return None, None

    def copy(self):
        return Board(self.cells, self.heights, self.current_player,
                     self.last_move, self.winner_player, self.winning_line)

    # ------------------------------------------------------------ queries
    def legal_moves(self):
        """Columns that are not full, centre first."""
        return tuple(c for c in rules.CENTER_FIRST if self.heights[c] < ROWS)

    def is_legal(self, col):
        return 0 <= col < COLS and self.heights[col] < ROWS

    def landing_row(self, col):
        """The row a disc dropped into `col` would rest on."""
        if not self.is_legal(col):
            raise IllegalMove("column %s is full" % rules.column_name(col)
                              if 0 <= col < COLS else "no such column")
        return self.heights[col]

    def cell(self, row, col):
        return self.cells[rules.index(row, col)]

    @property
    def disc_count(self):
        return sum(self.heights)

    def is_full(self):
        return all(h >= ROWS for h in self.heights)

    def is_terminal(self):
        return self.winner_player is not None or self.is_full()

    def legal_move_count(self):
        return len(self.legal_moves())

    @property
    def result(self):
        """None while the game is running, else 'win', 'draw'."""
        if self.winner_player is not None:
            return "win"
        if self.is_full():
            return "draw"
        return None

    # ------------------------------------------------------------ moves
    def drop(self, col):
        """Return the position after `current_player` drops a disc into `col`."""
        if self.winner_player is not None:
            raise IllegalMove("the game is already over")
        if not (0 <= col < COLS):
            raise IllegalMove("no such column")
        if self.heights[col] >= ROWS:
            raise IllegalMove("column %s is full" % rules.column_name(col))

        row = self.heights[col]
        i = rules.index(row, col)
        player = self.current_player
        cells = self.cells[:i] + (player,) + self.cells[i + 1:]
        heights = self.heights[:col] + (row + 1,) + self.heights[col + 1:]
        line = self._line_through(i, player, cells)
        return Board(cells, heights, rules.other(player), i,
                     player if line else None, line)

    @staticmethod
    def _line_through(i, player, cells):
        """The four cells of a winning line through `i`, or None."""
        r, c = rules.row_of(i), rules.col_of(i)
        for dr, dc in rules.DIRECTIONS:
            cells_in_line = [i]
            for sign in (1, -1):
                rr, cc = r + dr * sign, c + dc * sign
                while (0 <= rr < ROWS and 0 <= cc < COLS
                       and cells[rules.index(rr, cc)] == player):
                    cells_in_line.append(rules.index(rr, cc))
                    rr += dr * sign
                    cc += dc * sign
            if len(cells_in_line) >= WIN_LENGTH:
                # Sort along the direction, then keep the run of four that
                # contains the disc we just played.
                cells_in_line.sort(key=lambda k: dr * rules.row_of(k) + dc * rules.col_of(k))
                pos = cells_in_line.index(i)
                start = max(0, min(pos - WIN_LENGTH + 1, len(cells_in_line) - WIN_LENGTH))
                return tuple(cells_in_line[start:start + WIN_LENGTH])
        return None

    # ------------------------------------------------------------ text
    def to_text(self):
        """ASCII picture of the position, useful in tests and logs."""
        symbols = {EMPTY: ".", rules.PLAYER_ONE: "X", rules.PLAYER_TWO: "O"}
        lines = [" ".join(rules.COLUMN_LETTERS)]
        for row in range(ROWS - 1, -1, -1):
            lines.append(" ".join(symbols[self.cell(row, c)] for c in range(COLS)))
        return "\n".join(lines)

    def __repr__(self):
        return "Board(moves=%d, to_move=%d, winner=%r)" % (
            self.disc_count, self.current_player, self.winner_player)
