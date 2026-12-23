"""Baselines the AI is measured against.

A random player is the baseline the proposal asks for: it picks a legal column
uniformly at random. It implements the same single method the real AI exposes,
so the benchmark can swap one for the other without touching the game loop.
"""

import random


class RandomPlayer:
    """Picks a uniformly random legal column."""

    name = "random"

    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def choose_move(self, state, level=None):
        moves = state.legal_moves()
        if not moves:
            raise ValueError("no legal move in this position")
        return self.rng.choice(moves)


class GreedyPlayer:
    """Takes a win if one exists, otherwise a random legal column.

    Not used in the delivered benchmark table; it exists as a slightly harder
    baseline to show what the threat check alone is worth.
    """

    name = "greedy-random"

    def __init__(self, seed=None):
        from . import minimax
        self._minimax = minimax
        self.rng = random.Random(seed)

    def choose_move(self, state, level=None):
        from game import rules
        wins = self._minimax.winning_columns(state, state.current_player)
        if wins:
            return self.rng.choice(wins)
        blocks = self._minimax.winning_columns(state, rules.other(state.current_player))
        if blocks:
            return self.rng.choice(blocks)
        return self.rng.choice(state.legal_moves())
