"""The one interface between the game and the AI.

Everything that wants an AI move calls `choose_move(state, level)`. The game
never imports the search, the evaluation or the levels directly, so the AI can
be swapped (a random baseline, a future opening book, a deeper search) without
touching the engine or the front end.

`state` is a game.board.Board: it carries the cells, the column heights, the
side to move and the terminal flags. The AI returns a column index, or raises
ValueError if the position has no legal move.
"""

import config

from game import rules

from . import minimax


def level_settings(level):
    """The depth and time cap configured for a level."""
    try:
        return config.AI_LEVELS[int(level)]
    except (KeyError, TypeError, ValueError):
        raise ValueError("unknown AI level: %r (have %s)"
                         % (level, sorted(config.AI_LEVELS)))


def choose_move(state, level=config.DEFAULT_LEVEL):
    """Return the column the AI plays in `state`.

    Order of decisions:
      1. a column that wins immediately;
      2. otherwise a column that stops the opponent winning immediately
         (the threat check - it runs before any search);
      3. otherwise the minimax + alpha-beta search at this level's depth.
    """
    if state.is_terminal():
        raise ValueError("the game is over, there is no move to choose")

    moves = state.legal_moves()
    if not moves:
        raise ValueError("no legal move in this position")

    settings = level_settings(level)
    me = state.current_player
    opponent = rules.other(me)

    # 1. Win now if we can.
    wins = minimax.winning_columns(state, me)
    if wins:
        return _pick(state, wins, me)

    # 2. Block the opponent's win. With two separate threats the position is
    #    lost anyway; block the one that helps us most.
    threats = minimax.winning_columns(state, opponent)
    if threats:
        return _pick(state, threats, me)

    # 3. Search.
    result = minimax.search(state, settings["depth"], settings["time_limit"])
    return result.column


def _pick(state, columns, player):
    """Among equally urgent columns, prefer the one that builds most."""
    if len(columns) == 1:
        return columns[0]
    return max(columns, key=lambda c: (minimax.disc_pairs(state, c, player),
                                       -abs(c - rules.COLS // 2)))


def analyse(state, level=config.DEFAULT_LEVEL):
    """Same decision as choose_move, with the search numbers attached."""
    settings = level_settings(level)
    result = minimax.search(state, settings["depth"], settings["time_limit"])
    result.reason = result.reason or "search"
    return result
