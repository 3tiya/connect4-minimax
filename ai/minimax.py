"""Minimax with alpha-beta pruning (Track 1), plus the threat check.

The AI never touches the screen and never touches the rules directly beyond
the Board interface it is given. It reads a position, searches it, and returns
a column.

Three things make the search strong at a small cost, and they are applied in
this order:

1. The threat check, before any search at all. If the AI can win with one
   disc, it plays it. If the opponent can win with one disc, it blocks it.
   That single rule stops the AI from losing to a threat it could have seen
   without searching.
2. Move ordering, by how many disc pairs a move creates (plus a centre
   preference). Alpha-beta only prunes well when good moves come first.
3. Alpha-beta minimax, with a depth limit and the heuristic from
   ai/evaluation.py at the leaves. Wins are scored as a large terminal value
   minus the distance to them, so the AI prefers to win sooner and lose later.

Level 4 also runs iterative deepening under a time cap: it searches depth 1,
then 2, then 3... up to its target depth, and if the cap runs out it keeps the
move from the last depth it finished.
"""

import time

from game import rules

from . import evaluation

INF = float("inf")
WIN_SCORE = 1_000_000
MAX_DEPTH = 64

# All eight neighbours, for counting the disc pairs a move creates.
_NEIGHBOURS = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))


class _SearchTimeout(Exception):
    """Raised inside the search when the time cap is reached."""


class SearchResult:
    """Everything the caller may want to know about one decision."""

    __slots__ = ("column", "score", "depth", "nodes", "elapsed", "reason")

    def __init__(self, column, score=0, depth=0, nodes=0, elapsed=0.0, reason=""):
        self.column = column
        self.score = score
        self.depth = depth
        self.nodes = nodes
        self.elapsed = elapsed
        self.reason = reason

    def __repr__(self):
        return ("SearchResult(column=%s, score=%s, depth=%d, nodes=%d, "
                "elapsed=%.3fs, reason=%s)" % (self.column, self.score, self.depth,
                                               self.nodes, self.elapsed, self.reason))


# ------------------------------------------------------------------ helpers
def _count(cells, row, col, dr, dc, player):
    """How many `player` discs run from (row, col) in one direction."""
    n = 0
    r, c = row + dr, col + dc
    while 0 <= r < rules.ROWS and 0 <= c < rules.COLS and cells[rules.index(r, c)] == player:
        n += 1
        r += dr
        c += dc
    return n


def would_win(board, col, player):
    """Would `player` win immediately by dropping into `col`?"""
    if not board.is_legal(col):
        return False
    row = board.heights[col]
    cells = board.cells
    for dr, dc in rules.DIRECTIONS:
        run = (1 + _count(cells, row, col, dr, dc, player)
               + _count(cells, row, col, -dr, -dc, player))
        if run >= rules.WIN_LENGTH:
            return True
    return False


def disc_pairs(board, col, player):
    """How many of `player`'s discs touch the cell this move would fill.

    This is the move-ordering signal from the proposal: a move that touches
    more of your own discs builds more lines at once.
    """
    if not board.is_legal(col):
        return 0
    row = board.heights[col]
    cells = board.cells
    pairs = 0
    for dr, dc in _NEIGHBOURS:
        r, c = row + dr, col + dc
        if 0 <= r < rules.ROWS and 0 <= c < rules.COLS and cells[rules.index(r, c)] == player:
            pairs += 1
    return pairs


def winning_columns(board, player):
    """Every column that wins for `player` right now."""
    return [col for col in board.legal_moves() if would_win(board, col, player)]


def order_moves(board, moves, player=None):
    """Sort moves best-first: wins, then blocks, then disc pairs, then centre."""
    player = board.current_player if player is None else player
    opponent = rules.other(player)

    def priority(col):
        if would_win(board, col, player):
            return 1_000_000
        block = 100_000 if would_win(board, col, opponent) else 0
        return block + disc_pairs(board, col, player) * 100 - abs(col - rules.COLS // 2)

    return sorted(moves, key=priority, reverse=True)


# ------------------------------------------------------------------ search
class _Context:
    __slots__ = ("nodes", "deadline")

    def __init__(self, deadline=None):
        self.nodes = 0
        self.deadline = deadline

    def check_time(self):
        if self.deadline is not None and (self.nodes & 511) == 0:
            if time.perf_counter() > self.deadline:
                raise _SearchTimeout


def _negamax(board, depth, alpha, beta, ctx):
    """Score for `board.current_player` to move. Positive is good for them."""
    ctx.nodes += 1
    ctx.check_time()

    if board.winner_player is not None:
        # The player who just moved won. With `depth` plies left, a win that
        # arrives sooner scores higher, so a loss that arrives later is less bad.
        return -(WIN_SCORE + depth)
    if depth <= 0:
        return evaluation.evaluate(board, board.current_player)

    moves = board.legal_moves()
    if not moves:  # full board, no winner
        return 0

    best = -INF
    for col in order_moves(board, moves):
        child = board.drop(col)
        score = -_negamax(child, depth - 1, -beta, -alpha, ctx)
        if score > best:
            best = score
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break  # this branch cannot change the result: prune it
    return best


def _root(board, depth, ctx):
    """Best score and every column that reaches it, at one fixed depth."""
    best_score = -INF
    best_cols = []
    alpha, beta = -INF, INF
    for col in order_moves(board, board.legal_moves()):
        child = board.drop(col)
        score = -_negamax(child, depth - 1, -beta, -alpha, ctx)
        if score > best_score:
            best_score, best_cols = score, [col]
        elif score == best_score:
            best_cols.append(col)
        if best_score > alpha:
            alpha = best_score
    return best_score, best_cols


def search(board, depth, time_limit=None):
    """Iterative-deepening search. Returns a SearchResult."""
    depth = max(1, min(int(depth), MAX_DEPTH))
    moves = board.legal_moves()
    if not moves:
        raise ValueError("no legal move in this position")
    if len(moves) == 1:
        return SearchResult(moves[0], depth=1, reason="only move")

    started = time.perf_counter()
    deadline = None if not time_limit else started + float(time_limit)
    ctx = _Context(deadline)

    best = None
    for d in range(1, depth + 1):
        try:
            score, cols = _root(board, d, ctx)
        except _SearchTimeout:
            break
        best = SearchResult(cols[0], score, d, ctx.nodes, time.perf_counter() - started)
        if deadline is not None and time.perf_counter() > deadline:
            break
        # A forced win or loss will not change with more depth.
        if abs(score) >= WIN_SCORE - MAX_DEPTH:
            break

    if best is None:
        # The time cap hit before even depth 1 finished: fall back to the
        # first ordered move so the game never stalls.
        best = SearchResult(order_moves(board, moves)[0], 0, 0, ctx.nodes,
                            time.perf_counter() - started, "timeout")
    return best
