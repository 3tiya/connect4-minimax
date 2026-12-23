"""Entry point: menu, side selection, AI level, and the pygame game loop.

Run it with:

    python main.py

This file is the only place that connects the three layers: the engine
(game/), the AI (ai/interface.choose_move) and the drawing (ui/render.py).
"""

import sys
import threading

import pygame

import config
from ai import interface as ai_interface
from game import rules
from game.board import Board
from ui.render import DropAnimation, Renderer

MENU = "menu"
GAME = "game"

HUMAN_FIRST = "human"
AI_FIRST = "ai"


class App:
    """Menu + game, driven by pygame events.

    `handle_event`, `update` and `draw` are separate so a headless script can
    drive a real game without opening a window.
    """

    def __init__(self, screen):
        self.screen = screen
        self.view = Renderer(screen)
        self.running = True
        self.scene = MENU
        self.level = config.DEFAULT_LEVEL
        self.side = HUMAN_FIRST
        self.time_s = 0.0
        self._hover = None
        self._new_game()

    # ------------------------------------------------------------ setup
    def _new_game(self):
        self.board = Board.new()
        self.human_player = rules.PLAYER_ONE if self.side == HUMAN_FIRST else rules.PLAYER_TWO
        self.ai_player = rules.other(self.human_player)
        self.animation = None
        self.thinking = False
        self.ai_thread = None
        self.ai_move = None
        self.ai_error = None
        self.message = ""
        self.over = False
        self.hover_col = None
        self.ai_start_delay = config.AI_FIRST_DELAY if self.side == AI_FIRST else 0.0

    def start_game(self):
        self._new_game()
        self.scene = GAME

    def restart(self):
        level, side = self.level, self.side
        self._new_game()
        self.level, self.side = level, side
        self.scene = GAME

    def back_to_menu(self):
        self.scene = MENU
        self._new_game()

    # ------------------------------------------------------------ events
    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.running = False
            return
        if event.type == pygame.MOUSEMOTION:
            self._hover = event.pos
        if self.scene == MENU:
            self._menu_event(event)
        else:
            self._game_event(event)

    def _menu_event(self, event):
        layout = self.view.menu_layout()
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_q):
                self.running = False
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.start_game()
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_TAB):
                self.side = AI_FIRST if self.side == HUMAN_FIRST else HUMAN_FIRST
            elif pygame.K_1 <= event.key <= pygame.K_4:
                self.level = event.key - pygame.K_0
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if layout["human"].collidepoint(pos):
                self.side = HUMAN_FIRST
            elif layout["ai"].collidepoint(pos):
                self.side = AI_FIRST
            elif layout["start"].collidepoint(pos):
                self.start_game()
            else:
                for index, rect in enumerate(layout["levels"]):
                    if rect.collidepoint(pos):
                        self.level = index + 1

    def _game_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.back_to_menu()
            elif event.key == pygame.K_q:
                self.running = False
            elif event.key == pygame.K_r:
                self.restart()
            elif pygame.K_1 <= event.key <= pygame.K_4 and not self.over:
                # Switching level mid-game is allowed; it only affects the AI.
                self.level = event.key - pygame.K_0
        elif event.type == pygame.MOUSEMOTION:
            self.hover_col = self.view.column_at(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.over:
                return
            col = self.view.column_at(event.pos)
            if col is not None and self._human_can_move():
                self.play(col)

    # ------------------------------------------------------------ play
    def _human_can_move(self):
        return (not self.over and self.animation is None and not self.thinking
                and self.board.current_player == self.human_player)

    def play(self, col):
        """Drop a disc into `col` for whoever is to move. Returns the new Board."""
        if self.over or self.animation is not None:
            return self.board
        if not self.board.is_legal(col):
            return self.board
        row = self.board.heights[col]
        player = self.board.current_player
        self.board = self.board.drop(col)
        self.animation = DropAnimation(col, row, player)
        self.hover_col = None
        return self.board

    def _start_ai(self):
        self.thinking = True
        self.ai_move = None
        self.ai_error = None
        snapshot = self.board
        level = self.level

        def work():
            try:
                self.ai_move = ai_interface.choose_move(snapshot, level)
            except Exception as exc:  # keep the UI alive, show the reason
                self.ai_error = exc

        self.ai_thread = threading.Thread(target=work, daemon=True)
        self.ai_thread.start()

    def _finish_animation(self):
        self.animation = None
        if self.board.winner_player is not None:
            self.over = True
            if self.board.winner_player == self.human_player:
                self.message = "You win!"
            else:
                self.message = "AI wins"
        elif self.board.is_full():
            self.over = True
            self.message = "Draw - the board is full"

    # ------------------------------------------------------------ update
    def update(self, dt):
        self.time_s += dt
        if self.scene != GAME:
            return
        if self.animation is not None:
            self.animation.update(dt)
            if self.animation.finished:
                self._finish_animation()
            return
        if self.over:
            return

        if self.thinking:
            if self.ai_thread is not None and self.ai_thread.is_alive():
                return
            self.thinking = False
            if self.ai_error is not None:
                self.message = "AI error: %s" % self.ai_error
                self.over = True
                return
            if self.ai_move is None:
                return
            self.play(self.ai_move)
            return

        if self.board.current_player == self.ai_player:
            if self.ai_start_delay > 0:
                self.ai_start_delay = max(0.0, self.ai_start_delay - dt)
                return
            self._start_ai()

    # ------------------------------------------------------------ draw
    def draw(self):
        if self.scene == MENU:
            self.view.draw_menu(self.side == HUMAN_FIRST, self.level, self._hover)
            return
        self.view.draw_background()
        subtitle = "%s   -   you play %s" % (
            config.AI_LEVELS[self.level]["label"],
            "first" if self.side == HUMAN_FIRST else "second")
        self.view.draw_header(subtitle, self.human_player)
        self.view.draw_board_frame()
        hide = rules.index(self.animation.row, self.animation.col) if self.animation else None
        self.view.draw_discs(self.board, hide_index=hide)
        if self._human_can_move():
            self.view.draw_hover(self.board, self.hover_col, self.human_player)
        self.view.draw_animation(self.animation)
        if self.over:
            accent = config.COLOR_ACCENT
            if self.board.winner_player == self.human_player:
                accent = config.COLOR_P1
            elif self.board.winner_player is not None:
                accent = config.COLOR_P2
            self.view.draw_result_panel(self.message, "R restart    Esc menu", accent)
        self.view.draw_winning_line(self.board, self.time_s)
        self.view.draw_status(self.board, self.human_player, self.level,
                              message=self.message if self.over else "",
                              thinking=self.thinking)

    # ------------------------------------------------------------ loop
    def run(self):
        clock = pygame.time.Clock()
        while self.running:
            dt = clock.tick(60) / 1000.0
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.draw()
            pygame.display.flip()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_caption(config.CAPTION)
    screen = pygame.display.set_mode((config.WINDOW_WIDTH, config.WINDOW_HEIGHT))
    app = App(screen)
    if "--level" in argv:
        app.level = int(argv[argv.index("--level") + 1])
    if "--ai-first" in argv:
        app.side = AI_FIRST
    app.run()
    pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
