"""Drive the real pygame front end offscreen and save screenshots.

The window is never shown (SDL's dummy video driver), but every frame comes
from the same App, renderer and game loop the player uses: the human moves are
injected as mouse clicks, the AI moves come from ai/interface.choose_move.

    python experiments/screenshots.py
"""

import os
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import pygame  # noqa: E402  (must come after the SDL settings)

import config  # noqa: E402
from ai.baselines import GreedyPlayer  # noqa: E402
from game import rules  # noqa: E402
from main import AI_FIRST, HUMAN_FIRST, App  # noqa: E402

SHOTS = os.path.join(ROOT, "screenshots")
STEP = 1.0 / 60.0


def save(app, name):
    app.draw()
    path = os.path.join(SHOTS, name)
    pygame.image.save(app.screen, path)
    print("saved", os.path.relpath(path, ROOT))
    return path


def click_column(app, col):
    x = app.view.cell_center(col, 0)[0]
    y = app.view.cell_center(col, 2)[1]
    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": (x, y), "button": 1}))
    app.handle_event(pygame.event.Event(pygame.MOUSEMOTION, {"pos": (x, y), "rel": (0, 0), "buttons": (0, 0, 0)}))


def hover_column(app, col):
    x = app.view.cell_center(col, 0)[0]
    y = app.view.cell_center(col, 2)[1]
    app.handle_event(pygame.event.Event(pygame.MOUSEMOTION, {"pos": (x, y), "rel": (0, 0), "buttons": (0, 0, 0)}))


def advance(app, seconds):
    for _ in range(max(1, int(seconds / STEP))):
        app.update(STEP)


def settle(app, limit=30.0):
    """Run the loop until the AI has answered and every animation is done."""
    spent = 0.0
    while spent < limit:
        app.update(STEP)
        spent += STEP
        human_turn = app.board.current_player == app.human_player
        if not app.thinking and app.animation is None and (app.over or human_turn):
            return spent
        time.sleep(0.001)
    raise RuntimeError("the game did not settle in %.0fs" % limit)


def main():
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_caption(config.CAPTION)
    screen = pygame.display.set_mode((config.WINDOW_WIDTH, config.WINDOW_HEIGHT))
    app = App(screen)
    os.makedirs(SHOTS, exist_ok=True)

    # 1. Menu, with level 3 highlighted.
    app.level = 3
    app.side = HUMAN_FIRST
    hover = app.view.menu_layout()["levels"][2].center
    app.handle_event(pygame.event.Event(pygame.MOUSEMOTION, {"pos": hover, "rel": (0, 0), "buttons": (0, 0, 0)}))
    save(app, "01_menu.png")

    # 2. A fresh game, human first, level 3.
    app.start_game()
    save(app, "02_game_start.png")

    # 3. A real click on the centre column, caught mid-fall.
    click_column(app, 3)
    advance(app, 0.20)
    save(app, "03_gravity_drop.png")
    settle(app)

    # 4. Play on a few moves; the human is a simple threat-aware player so the
    #    game is a real one and the AI has to answer properly.
    human = GreedyPlayer(seed=4)
    mid_saved = False
    thinking_saved = False
    guard = 0
    while not app.over and guard < 40:
        guard += 1
        if app.board.current_player != app.human_player:
            settle(app)
            continue
        if app.thinking:
            settle(app)
            continue
        col = human.choose_move(app.board)
        click_column(app, col)
        if not thinking_saved:
            advance(app, 0.4)          # let the disc land
            app.update(STEP)           # the AI starts thinking
            if app.thinking:
                save(app, "05_ai_thinking.png")
                thinking_saved = True
        settle(app)
        if not mid_saved and app.board.disc_count >= 10:
            hover_column(app, 5)
            save(app, "04_midgame_hover.png")
            mid_saved = True

    if not mid_saved:
        hover_column(app, 5)
        save(app, "04_midgame_hover.png")

    # 5. The end of the game.
    if not app.over:
        raise RuntimeError("the game did not finish")
    advance(app, 0.6)  # let the winning ring pulse once
    save(app, "06_game_over.png")
    print("final position:", app.message, "| moves:", app.board.disc_count)
    print(app.board.to_text())

    # 6. Side selection: the AI opens the game.
    app.back_to_menu()
    app.side = AI_FIRST
    app.level = 4
    app.start_game()
    app.update(STEP)
    save(app, "07_ai_first.png")
    settle(app)
    print("AI opened with:", rules.column_name(app.board.last_move % rules.COLS))

    pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
