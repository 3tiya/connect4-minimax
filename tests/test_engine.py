"""Engine and AI tests. Run with:  python -m unittest discover -s tests -v"""

import unittest

from ai import interface as ai_interface
from ai import minimax
from ai.baselines import RandomPlayer
from game import rules
from game.board import Board, IllegalMove


def rows(*lines):
    return list(lines)


class RulesTests(unittest.TestCase):
    def test_window_count(self):
        # 24 horizontal + 21 vertical + 12 + 12 diagonal lines of four.
        self.assertEqual(len(rules.WINDOWS), 69)

    def test_other(self):
        self.assertEqual(rules.other(rules.PLAYER_ONE), rules.PLAYER_TWO)
        self.assertEqual(rules.other(rules.PLAYER_TWO), rules.PLAYER_ONE)


class GravityTests(unittest.TestCase):
    def test_disc_falls_to_lowest_free_cell(self):
        board = Board.new()
        self.assertEqual(board.landing_row(3), 0)
        board = board.drop(3)
        self.assertEqual(board.landing_row(3), 1)
        board = board.drop(3)
        self.assertEqual(board.landing_row(3), 2)
        board = board.drop(3)
        self.assertEqual(board.cell(0, 3), rules.PLAYER_ONE)
        self.assertEqual(board.cell(1, 3), rules.PLAYER_TWO)
        self.assertEqual(board.cell(2, 3), rules.PLAYER_ONE)

    def test_turn_alternates(self):
        board = Board.new()
        self.assertEqual(board.current_player, rules.PLAYER_ONE)
        self.assertEqual(board.drop(0).current_player, rules.PLAYER_TWO)

    def test_full_column_is_illegal(self):
        board = Board.new()
        for _ in range(rules.ROWS):
            board = board.drop(6)
        self.assertNotIn(6, board.legal_moves())
        with self.assertRaises(IllegalMove):
            board.drop(6)

    def test_bad_column_is_illegal(self):
        with self.assertRaises(IllegalMove):
            Board.new().drop(7)
        with self.assertRaises(IllegalMove):
            Board.new().drop(-1)

    def test_boards_are_immutable(self):
        board = Board.new()
        other = board.drop(2)
        self.assertEqual(board.disc_count, 0)
        self.assertEqual(other.disc_count, 1)
        self.assertEqual(board.heights[2], 0)


class WinDetectionTests(unittest.TestCase):
    def test_horizontal_win(self):
        board = Board.new()
        for col in (0, 1, 2, 3):
            board = board.drop(col)
            if col != 3:
                board = board.drop(col)  # the other player answers in the same column
        self.assertEqual(board.winner_player, rules.PLAYER_ONE)
        self.assertEqual(sorted(board.winning_line), [0, 1, 2, 3])

    def test_vertical_win(self):
        board = Board.new()
        for _ in range(4):
            board = board.drop(4)
            if board.winner_player is None:
                board = board.drop(0)
        self.assertEqual(board.winner_player, rules.PLAYER_ONE)

    def test_diagonal_up_right(self):
        # X on (0,0) (1,1) (2,2) (3,3); O fills the cells underneath.
        board = Board.from_rows([
            ".......",
            ".......",
            "...X...",
            "..XO...",
            ".XOO...",
            "XOOO...",
        ], current_player=rules.PLAYER_TWO)
        self.assertEqual(board.winner_player, rules.PLAYER_ONE)
        self.assertEqual(len(board.winning_line), 4)

    def test_diagonal_up_left(self):
        # X on (0,6) (1,5) (2,4) (3,3), mirrored.
        board = Board.from_rows([
            ".......",
            ".......",
            "...X...",
            "...OX..",
            "...OOX.",
            "...OOOX",
        ], current_player=rules.PLAYER_TWO)
        self.assertEqual(board.winner_player, rules.PLAYER_ONE)

    def test_three_in_a_row_is_not_a_win(self):
        board = Board.from_rows([
            ".......",
            ".......",
            ".......",
            ".......",
            "OOO....",
            "XXX....",
        ], current_player=rules.PLAYER_ONE)
        self.assertIsNone(board.winner_player)

    def test_winning_line_is_four_cells(self):
        board = Board.from_rows([
            ".......",
            ".......",
            ".......",
            ".......",
            "OO.....",
            "XXXX...",
        ], current_player=rules.PLAYER_TWO)
        self.assertEqual(board.winner_player, rules.PLAYER_ONE)
        self.assertEqual(len(board.winning_line), 4)

    def test_draw_detection(self):
        # A full board with no line of four.
        board = Board.from_rows([
            "OXXOXOX",
            "OOOXXXO",
            "OXXOOOX",
            "XOOXXOX",
            "XOXOOXX",
            "XOOOXXO",
        ], current_player=rules.PLAYER_ONE)
        self.assertIsNone(board.winner_player)
        self.assertTrue(board.is_full())
        self.assertEqual(board.result, "draw")
        self.assertTrue(board.is_terminal())


class EvaluationTests(unittest.TestCase):
    def test_zero_sum(self):
        board = Board.new()
        for col in (3, 3, 2, 4, 4):
            board = board.drop(col)
        from ai import evaluation
        one = evaluation.evaluate(board, rules.PLAYER_ONE)
        two = evaluation.evaluate(board, rules.PLAYER_TWO)
        self.assertEqual(one, -two)

    def test_centre_disc_scores_higher_than_corner(self):
        from ai import evaluation
        centre = Board.new().drop(3)
        corner = Board.new().drop(0)
        self.assertGreater(evaluation.evaluate(centre, rules.PLAYER_ONE),
                           evaluation.evaluate(corner, rules.PLAYER_ONE))

    def test_three_in_a_row_beats_two(self):
        from ai import evaluation
        three = Board.from_rows([
            ".......", ".......", ".......", ".......", ".......", "XXX....",
        ], current_player=rules.PLAYER_TWO)
        two = Board.from_rows([
            ".......", ".......", ".......", ".......", ".......", "XX.....",
        ], current_player=rules.PLAYER_TWO)
        self.assertGreater(evaluation.evaluate(three, rules.PLAYER_ONE),
                           evaluation.evaluate(two, rules.PLAYER_ONE))


class ThreatCheckTests(unittest.TestCase):
    WIN_NOW = [
        ".......",
        ".......",
        ".......",
        ".......",
        "OOO....",
        "XXX....",
    ]

    def test_takes_an_immediate_win(self):
        board = Board.from_rows(self.WIN_NOW, current_player=rules.PLAYER_ONE)
        for level in config_levels():
            self.assertEqual(ai_interface.choose_move(board, level), 3)

    def test_blocks_an_immediate_threat(self):
        board = Board.from_rows(self.WIN_NOW, current_player=rules.PLAYER_TWO)
        # O cannot win yet (its three are on row 1 and column 3 is empty on
        # row 0), so the only sane move is to block X at column 3.
        for level in config_levels():
            self.assertEqual(ai_interface.choose_move(board, level), 3)

    def test_would_win_helper(self):
        board = Board.from_rows(self.WIN_NOW, current_player=rules.PLAYER_ONE)
        self.assertTrue(minimax.would_win(board, 3, rules.PLAYER_ONE))
        self.assertFalse(minimax.would_win(board, 3, rules.PLAYER_TWO))
        self.assertFalse(minimax.would_win(board, 0, rules.PLAYER_ONE))


class MoveChoiceTests(unittest.TestCase):
    def test_always_returns_a_legal_column(self):
        rng = RandomPlayer(seed=11)
        for game in range(20):
            board = Board.new()
            while not board.is_terminal():
                if board.current_player == rules.PLAYER_ONE:
                    col = ai_interface.choose_move(board, 1)
                else:
                    col = rng.choose_move(board)
                self.assertIn(col, board.legal_moves())
                board = board.drop(col)

    def test_search_prefers_a_win(self):
        board = Board.from_rows([
            ".......",
            ".......",
            ".......",
            "OOO....",
            "XXX....",
            "OOO....",
        ], current_player=rules.PLAYER_ONE)
        # X wins by dropping on column 3, row 3.
        self.assertEqual(ai_interface.choose_move(board, 3), 3)

    def test_terminal_position_raises(self):
        board = Board.from_rows([
            ".......",
            ".......",
            ".......",
            ".......",
            "OOO....",
            "XXXX...",
        ], current_player=rules.PLAYER_TWO)
        with self.assertRaises(ValueError):
            ai_interface.choose_move(board, 2)

    def test_unknown_level_raises(self):
        with self.assertRaises(ValueError):
            ai_interface.choose_move(Board.new(), 9)


def config_levels():
    import config
    return sorted(config.AI_LEVELS)


if __name__ == "__main__":
    unittest.main()
