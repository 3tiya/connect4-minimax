"""Headless experiment: how often does each AI level beat a random opponent?

No pygame, no window: the engine and the AI are imported directly, so a whole
game runs in milliseconds (except the deep levels, which really do search).

    python -m experiments.benchmark --games 40
    python -m experiments.benchmark --levels 4 --games 10     # resume / top up
    python -m experiments.benchmark --report-only

Results are merged into results/win_rates.json after every game, so a long run
can be stopped and continued, and the table is rebuilt from that file.

Also supported: a head-to-head ladder between two AI levels, which is the
search-depth comparison the course guide asks for as evidence:

    python -m experiments.benchmark --h2h 4 3 --h2h-games 12
"""

import argparse
import csv
import json
import os
import random
import sys
import time

if __package__ in (None, ""):  # allow `python experiments/benchmark.py`
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
from ai import interface as ai_interface
from ai.baselines import RandomPlayer
from game import rules
from game.board import Board

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RESULTS = os.path.join(ROOT, "results")
WIN_RATES = os.path.join(RESULTS, "win_rates.json")
H2H = os.path.join(RESULTS, "head_to_head.json")


def _load(path, default):
    if os.path.exists(path):
        with open(path) as fh:
            return json.load(fh)
    return default


def _save(path, data):
    os.makedirs(RESULTS, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)
    os.replace(tmp, path)


def play_game(level, ai_player, seed):
    """One game: the AI at `level` against a random player.

    Returns a dict with the result ('ai', 'random' or 'draw'), the number of
    moves and the AI's total thinking time.
    """
    opponent = RandomPlayer(seed=seed * 7 + 1)
    board = Board.new()
    ai_seconds = 0.0
    ai_moves = 0
    moves = 0

    while not board.is_terminal():
        if board.current_player == ai_player:
            started = time.perf_counter()
            col = ai_interface.choose_move(board, level)
            ai_seconds += time.perf_counter() - started
            ai_moves += 1
        else:
            col = opponent.choose_move(board)
        if col not in board.legal_moves():
            raise RuntimeError("illegal move %r from %s" % (col, "AI" if board.current_player == ai_player else "random"))
        board = board.drop(col)
        moves += 1

    if board.winner_player is None:
        result = "draw"
    elif board.winner_player == ai_player:
        result = "ai"
    else:
        result = "random"
    return {"result": result, "moves": moves, "ai_seconds": ai_seconds, "ai_moves": ai_moves}


def run_level(level, games, base_seed, verbose=True):
    data = _load(WIN_RATES, {})
    entry = data.setdefault(str(level), {
        "level": level,
        "label": config.AI_LEVELS[level]["label"],
        "depth": config.AI_LEVELS[level]["depth"],
        "games": 0, "ai_wins": 0, "random_wins": 0, "draws": 0,
        "ai_seconds": 0.0, "ai_moves": 0, "move_log": [],
    })
    started = time.perf_counter()
    for n in range(games):
        index = entry["games"]
        seed = base_seed + level * 1000 + index
        # Alternate who starts, so the first-move advantage is shared.
        ai_player = rules.PLAYER_ONE if index % 2 == 0 else rules.PLAYER_TWO
        outcome = play_game(level, ai_player, seed)
        entry["games"] += 1
        entry["ai_wins"] += outcome["result"] == "ai"
        entry["random_wins"] += outcome["result"] == "random"
        entry["draws"] += outcome["result"] == "draw"
        entry["ai_seconds"] += outcome["ai_seconds"]
        entry["ai_moves"] += outcome["ai_moves"]
        entry["move_log"].append({
            "game": index, "seed": seed,
            "ai_player": "one" if ai_player == rules.PLAYER_ONE else "two",
            "result": outcome["result"], "moves": outcome["moves"],
        })
        _save(WIN_RATES, data)
        if verbose:
            print("  level %d game %2d/%d  seed=%d  ai=%s  -> %s in %d moves"
                  % (level, index + 1, entry["games"], seed,
                     "first" if ai_player == rules.PLAYER_ONE else "second",
                     outcome["result"], outcome["moves"]), flush=True)
    entry["last_run_seconds"] = round(time.perf_counter() - started, 1)
    _save(WIN_RATES, data)
    return entry


def run_head_to_head(strong, weak, games, base_seed, verbose=True):
    data = _load(H2H, {})
    key = "%d_vs_%d" % (strong, weak)
    entry = data.setdefault(key, {
        "strong": strong, "weak": weak, "games": 0,
        "strong_wins": 0, "weak_wins": 0, "draws": 0, "log": [],
    })
    for n in range(games):
        index = entry["games"]
        seed = base_seed + strong * 97 + weak * 13 + index
        rng = random.Random(seed)
        board = Board.new()
        strong_player = rules.PLAYER_ONE if index % 2 == 0 else rules.PLAYER_TWO
        while not board.is_terminal():
            level = strong if board.current_player == strong_player else weak
            board = board.drop(ai_interface.choose_move(board, level))
        if board.winner_player is None:
            result = "draw"
        elif board.winner_player == strong_player:
            result = "strong"
        else:
            result = "weak"
        entry["games"] += 1
        entry["strong_wins"] += result == "strong"
        entry["weak_wins"] += result == "weak"
        entry["draws"] += result == "draw"
        entry["log"].append({"game": index, "seed": seed, "result": result,
                             "strong_first": strong_player == rules.PLAYER_ONE})
        _save(H2H, data)
        if verbose:
            print("  level %d vs %d, game %2d/%d -> %s"
                  % (strong, weak, index + 1, entry["games"], result), flush=True)
    return entry


def _rate(wins, games):
    return 100.0 * wins / games if games else 0.0


def report():
    data = _load(WIN_RATES, {})
    if not data:
        print("no results yet")
        return
    rows = []
    for key in sorted(data, key=int):
        entry = data[key]
        games = entry["games"]
        avg_ms = 1000.0 * entry["ai_seconds"] / entry["ai_moves"] if entry["ai_moves"] else 0.0
        rows.append({
            "level": entry["level"],
            "label": entry["label"],
            "depth": entry["depth"],
            "games": games,
            "ai_wins": entry["ai_wins"],
            "random_wins": entry["random_wins"],
            "draws": entry["draws"],
            "ai_win_rate": round(_rate(entry["ai_wins"], games), 1),
            "loss_rate": round(_rate(entry["random_wins"], games), 1),
            "draw_rate": round(_rate(entry["draws"], games), 1),
            "avg_move_ms": round(avg_ms, 1),
        })

    header = "| Level | Search depth | Games | AI wins | Random wins | Draws | AI win rate | Avg move |"
    sep = "|---|---|---|---|---|---|---|---|"
    lines = [header, sep]
    for r in rows:
        lines.append("| %d - %s | %d | %d | %d | %d | %d | %.1f%% | %.1f ms |"
                     % (r["level"], r["label"].split(" - ")[1], r["depth"], r["games"],
                        r["ai_wins"], r["random_wins"], r["draws"], r["ai_win_rate"],
                        r["avg_move_ms"]))
    table = "\n".join(lines)

    with open(os.path.join(RESULTS, "win_rates.csv"), "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    with open(os.path.join(RESULTS, "win_rates.md"), "w") as fh:
        fh.write("# AI win rate against a random opponent\n\n")
        fh.write("Each game: the AI at the given level against a uniformly random player.\n")
        fh.write("Who starts alternates game by game, so the first-move advantage is shared.\n\n")
        fh.write(table + "\n")

    print(table)

    h2h = _load(H2H, {})
    if h2h:
        print("\n| Match | Games | Stronger wins | Weaker wins | Draws | Stronger win rate |")
        print("|---|---|---|---|---|---|")
        for key in sorted(h2h):
            e = h2h[key]
            print("| Level %d vs Level %d | %d | %d | %d | %d | %.1f%% |"
                  % (e["strong"], e["weak"], e["games"], e["strong_wins"],
                     e["weak_wins"], e["draws"], _rate(e["strong_wins"], e["games"])))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=config.BENCHMARK_GAMES,
                        help="games to add per level (default %(default)s)")
    parser.add_argument("--levels", type=int, nargs="+", default=None,
                        help="levels to run (default: all)")
    parser.add_argument("--seed", type=int, default=config.BENCHMARK_SEED)
    parser.add_argument("--h2h", type=int, nargs=2, metavar=("STRONG", "WEAK"),
                        help="run a head-to-head ladder between two levels")
    parser.add_argument("--h2h-games", type=int, default=12)
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args(argv)

    if args.report_only:
        report()
        return 0

    levels = args.levels or sorted(config.AI_LEVELS)
    if args.h2h:
        strong, weak = args.h2h
        run_head_to_head(strong, weak, args.h2h_games, args.seed)
    else:
        for level in levels:
            print("level %d (%s, depth %d)" % (level, config.AI_LEVELS[level]["label"],
                                               config.AI_LEVELS[level]["depth"]), flush=True)
            entry = run_level(level, args.games, args.seed)
            print("  -> %d games, AI %d, random %d, draws %d (%.1fs)"
                  % (entry["games"], entry["ai_wins"], entry["random_wins"],
                     entry["draws"], entry["last_run_seconds"]), flush=True)
    report()
    return 0


if __name__ == "__main__":
    sys.exit(main())
