"""All pygame drawing, and the gravity-drop animation.

Nothing in this module knows how the AI works: it draws whatever Board it is
handed. Nothing in game/ or ai/ imports this file, which is what keeps the
engine and the AI headless.
"""

import math

import pygame

import config
from game import rules

CELL = config.CELL
ROWS = rules.ROWS
COLS = rules.COLS
RADIUS = config.DISC_RADIUS
BOARD_RECT = pygame.Rect(config.BOARD_MARGIN_X, config.BOARD_TOP, CELL * COLS, CELL * ROWS)

_PLAYER_COLORS = {rules.PLAYER_ONE: config.COLOR_P1, rules.PLAYER_TWO: config.COLOR_P2}
_PLAYER_NAMES = {rules.PLAYER_ONE: "RED", rules.PLAYER_TWO: "YELLOW"}

_FONT_CANDIDATES = "dejavusans,liberationsans,arial,freesans"


def _shade(color, factor):
    """Lighten (factor > 1) or darken (factor < 1) an RGB colour."""
    return tuple(max(0, min(255, int(c * factor))) for c in color)


class DropAnimation:
    """A disc falling from above the board into its final cell."""

    def __init__(self, col, row, player, duration=None):
        self.col = col
        self.row = row
        self.player = player
        self.duration = config.DROP_SECONDS if duration is None else duration
        self.elapsed = 0.0

    def update(self, dt):
        self.elapsed = min(self.duration, self.elapsed + max(0.0, dt))

    @property
    def finished(self):
        return self.elapsed >= self.duration - 1e-9

    @property
    def progress(self):
        return 0.0 if self.duration <= 0 else min(1.0, self.elapsed / self.duration)

    @property
    def eased(self):
        # Accelerating, like a real fall, with a very small settle at the end.
        t = self.progress
        return t * t


class Renderer:
    def __init__(self, screen):
        self.screen = screen
        self.width = screen.get_width()
        self.height = screen.get_height()
        self.font_title = self._font(52, bold=True)
        self.font_big = self._font(64, bold=True)
        self.font_h1 = self._font(34, bold=True)
        self.font_h2 = self._font(24, bold=True)
        self.font_body = self._font(22)
        self.font_small = self._font(18)
        self._background = self._make_background()

    # ------------------------------------------------------------ helpers
    @staticmethod
    def _font(size, bold=False):
        try:
            return pygame.font.SysFont(_FONT_CANDIDATES, size, bold=bold)
        except Exception:
            return pygame.font.Font(None, size)

    def _make_background(self):
        surf = pygame.Surface((self.width, self.height)).convert()
        top, bottom = config.COLOR_BG_TOP, config.COLOR_BG_BOTTOM
        for y in range(self.height):
            t = y / max(1, self.height - 1)
            color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            pygame.draw.line(surf, color, (0, y), (self.width, y))
        return surf

    def cell_center(self, col, row):
        """Screen position of the centre of a cell. Row 0 is the bottom row."""
        x = BOARD_RECT.left + col * CELL + CELL // 2
        y = BOARD_RECT.top + (ROWS - 1 - row) * CELL + CELL // 2
        return x, y

    def column_at(self, pos):
        """Which column a screen x position points at, or None outside the board."""
        x, y = pos
        if not (BOARD_RECT.left <= x < BOARD_RECT.right):
            return None
        if not (BOARD_RECT.top <= y < BOARD_RECT.bottom):
            return None
        return (x - BOARD_RECT.left) // CELL

    # ------------------------------------------------------------ board
    def draw_background(self):
        self.screen.blit(self._background, (0, 0))

    def draw_header(self, subtitle="", human_player=rules.PLAYER_ONE):
        """Title in the middle, and who owns which colour in the corners."""
        title = self.font_title.render("CONNECT FOUR", True, config.COLOR_TEXT)
        rect = title.get_rect(midtop=(self.width // 2, 16))
        self.screen.blit(title, rect)
        if subtitle:
            sub = self.font_small.render(subtitle, True, config.COLOR_ACCENT)
            self.screen.blit(sub, sub.get_rect(midtop=(self.width // 2, rect.bottom + 2)))

        ai_player = rules.other(human_player)
        for label, player, x, align_right in (("YOU", human_player, 26, False),
                                              ("AI", ai_player, self.width - 26, True)):
            color = _PLAYER_COLORS[player]
            text = self.font_small.render("%s  %s" % (label, _PLAYER_NAMES[player]),
                                          True, color)
            y = 34
            if align_right:
                pygame.draw.circle(self.screen, color,
                                   (x - 30 - text.get_width() - 15, y + 10), 8)
                pos = text.get_rect(topright=(x - 30, y))
            else:
                pygame.draw.circle(self.screen, color, (x + 8, y + 10), 8)
                pos = text.get_rect(topleft=(x + 22, y))
            self.screen.blit(text, pos)

    def draw_board_frame(self):
        shadow = BOARD_RECT.inflate(24, 24).move(0, 6)
        pygame.draw.rect(self.screen, (8, 12, 20), shadow, border_radius=32)
        pygame.draw.rect(self.screen, config.COLOR_BOARD, BOARD_RECT, border_radius=26)
        pygame.draw.rect(self.screen, config.COLOR_BOARD_EDGE, BOARD_RECT, width=4, border_radius=26)
        for row in range(ROWS):
            for col in range(COLS):
                center = self.cell_center(col, row)
                pygame.draw.circle(self.screen, config.COLOR_HOLE, center, RADIUS + 4)

    def draw_disc(self, center, player, radius=RADIUS):
        color = _PLAYER_COLORS[player]
        pygame.draw.circle(self.screen, _shade(color, 0.55), center, radius)
        pygame.draw.circle(self.screen, color, center, radius - 3)
        highlight = (center[0] - radius // 3, center[1] - radius // 3)
        pygame.draw.circle(self.screen, _shade(color, 1.35), highlight, max(4, radius // 5))

    def draw_discs(self, board, hide_index=None):
        for i, value in enumerate(board.cells):
            if value == rules.EMPTY or i == hide_index:
                continue
            self.draw_disc(self.cell_center(rules.col_of(i), rules.row_of(i)), value)

    def draw_hover(self, board, col, human_player):
        """Column highlight plus a ghost disc where the disc would land."""
        if col is None or board.is_terminal() or not board.is_legal(col):
            return
        row = board.heights[col]
        column_rect = pygame.Rect(BOARD_RECT.left + col * CELL, BOARD_RECT.top, CELL, BOARD_RECT.height)
        tint = pygame.Surface(column_rect.size, pygame.SRCALPHA)
        tint.fill((255, 255, 255, 26))
        self.screen.blit(tint, column_rect.topleft)

        center = self.cell_center(col, row)
        ghost = pygame.Surface((RADIUS * 2 + 8, RADIUS * 2 + 8), pygame.SRCALPHA)
        pygame.draw.circle(ghost, _PLAYER_COLORS[human_player] + (90,),
                           (RADIUS + 4, RADIUS + 4), RADIUS - 3)
        self.screen.blit(ghost, (center[0] - RADIUS - 4, center[1] - RADIUS - 4))

    def draw_animation(self, animation):
        """Draw the falling disc at its current height."""
        if animation is None:
            return
        target_x, target_y = self.cell_center(animation.col, animation.row)
        start_y = BOARD_RECT.top - CELL
        y = start_y + (target_y - start_y) * animation.eased
        # A soft shadow that tightens as the disc approaches its cell.
        shadow_alpha = int(40 + 90 * animation.progress)
        shadow = pygame.Surface((RADIUS * 2, RADIUS * 2), pygame.SRCALPHA)
        pygame.draw.circle(shadow, (0, 0, 0, shadow_alpha), (RADIUS, RADIUS), RADIUS)
        self.screen.blit(shadow, (target_x - RADIUS, target_y - RADIUS))
        # Clip to the board so the disc slides in from behind its top edge.
        previous = self.screen.get_clip()
        self.screen.set_clip(BOARD_RECT)
        self.draw_disc((target_x, int(y)), animation.player)
        self.screen.set_clip(previous)

    def draw_winning_line(self, board, time_s):
        if board.winning_line is None:
            return
        pulse = 3 + 2 * math.sin(time_s * 6.0)
        for i in board.winning_line:
            center = self.cell_center(rules.col_of(i), rules.row_of(i))
            pygame.draw.circle(self.screen, config.COLOR_WIN_RING, center,
                               int(RADIUS + 4 + pulse), width=4)

    # ------------------------------------------------------------ text
    def draw_status(self, board, human_player, level, message="", thinking=False):
        """One centred line under the board, plus the key hints below it."""
        bar_y = BOARD_RECT.bottom + 22
        if message:
            label = message
        elif thinking:
            label = "AI is thinking..."
        elif board.current_player == human_player:
            label = "Your turn - click a column"
        else:
            label = "AI to move"
        color = config.COLOR_ACCENT if thinking else config.COLOR_TEXT
        text = self.font_h2.render(label, True, color)
        self.screen.blit(text, text.get_rect(midtop=(self.width // 2, bar_y)))

        hint = self.font_small.render("R restart    Esc menu    Q quit", True, config.COLOR_TEXT_DIM)
        self.screen.blit(hint, hint.get_rect(midtop=(self.width // 2, bar_y + 38)))

    def draw_result_panel(self, title, subtitle, accent):
        """A banner over the upper rows, so the winning line stays visible."""
        panel = pygame.Rect(BOARD_RECT.left + 48, BOARD_RECT.top + 34,
                            BOARD_RECT.width - 96, 150)
        surface = pygame.Surface(panel.size, pygame.SRCALPHA)
        surface.fill((6, 10, 18, 205))
        self.screen.blit(surface, panel.topleft)
        pygame.draw.rect(self.screen, accent, panel, width=2, border_radius=18)
        big = self.font_big.render(title, True, accent)
        self.screen.blit(big, big.get_rect(center=(panel.centerx, panel.centery - 22)))
        small = self.font_body.render(subtitle, True, config.COLOR_TEXT)
        self.screen.blit(small, small.get_rect(center=(panel.centerx, panel.centery + 42)))

    # ------------------------------------------------------------ menu
    def menu_layout(self):
        """Rectangles of every menu control, so drawing and clicking agree."""
        width = self.width
        side_y = 300
        side_w, side_h = 260, 66
        side_gap = 24
        side_left = width // 2 - (side_w * 2 + side_gap) // 2
        levels_y = 448
        level_w, level_h = 150, 74
        level_gap = 18
        levels_left = width // 2 - (level_w * 4 + level_gap * 3) // 2
        start_rect = pygame.Rect(0, 0, 300, 66)
        start_rect.midtop = (width // 2, 590)
        return {
            "human": pygame.Rect(side_left, side_y, side_w, side_h),
            "ai": pygame.Rect(side_left + side_w + side_gap, side_y, side_w, side_h),
            "levels": [pygame.Rect(levels_left + i * (level_w + level_gap), levels_y, level_w, level_h)
                       for i in range(4)],
            "start": start_rect,
        }

    def _button(self, rect, label, sublabel="", selected=False, hovered=False, accent=None):
        base = config.COLOR_PANEL_SELECTED if selected else config.COLOR_PANEL
        if hovered and not selected:
            base = _shade(base, 1.35)
        pygame.draw.rect(self.screen, base, rect, border_radius=14)
        border = accent or (config.COLOR_ACCENT if selected else (48, 66, 92))
        pygame.draw.rect(self.screen, border, rect, width=2, border_radius=14)
        text_color = config.COLOR_TEXT if selected else config.COLOR_TEXT_DIM
        if sublabel:
            top = self.font_h2.render(label, True, text_color)
            bottom = self.font_small.render(sublabel, True, text_color)
            block = top.get_height() + 2 + bottom.get_height()
            self.screen.blit(top, top.get_rect(center=(rect.centerx, rect.centery - block // 2 + top.get_height() // 2)))
            self.screen.blit(bottom, bottom.get_rect(center=(rect.centerx, rect.bottom - 18)))
        else:
            text = self.font_h2.render(label, True, text_color)
            self.screen.blit(text, text.get_rect(center=rect.center))

    def draw_menu(self, side_is_human, level, hover_pos=None):
        layout = self.menu_layout()
        self.draw_background()
        title = self.font_big.render("CONNECT FOUR", True, config.COLOR_TEXT)
        self.screen.blit(title, title.get_rect(midtop=(self.width // 2, 70)))
        sub = self.font_body.render("Minimax AI  -  alpha-beta pruning  -  pygame", True, config.COLOR_ACCENT)
        self.screen.blit(sub, sub.get_rect(midtop=(self.width // 2, 148)))

        # A small decorative board in the header.
        for i in range(4):
            color = _PLAYER_COLORS[rules.PLAYER_ONE if i % 2 == 0 else rules.PLAYER_TWO]
            pygame.draw.circle(self.screen, color, (self.width // 2 - 60 + i * 40, 210), 14)

        label = self.font_h2.render("WHO STARTS?", True, config.COLOR_TEXT_DIM)
        self.screen.blit(label, label.get_rect(midtop=(self.width // 2, 262)))
        self._button(layout["human"], "YOU", "red, first move",
                     selected=side_is_human,
                     hovered=layout["human"].collidepoint(hover_pos or (-1, -1)),
                     accent=config.COLOR_P1)
        self._button(layout["ai"], "AI", "yellow, second move",
                     selected=not side_is_human,
                     hovered=layout["ai"].collidepoint(hover_pos or (-1, -1)),
                     accent=config.COLOR_P2)

        label = self.font_h2.render("AI LEVEL", True, config.COLOR_TEXT_DIM)
        self.screen.blit(label, label.get_rect(midtop=(self.width // 2, 410)))
        for index, rect in enumerate(layout["levels"]):
            number = index + 1
            self._button(rect, "Level %d" % number,
                         config.AI_LEVELS[number]["label"].split(" - ")[1],
                         selected=(level == number),
                         hovered=rect.collidepoint(hover_pos or (-1, -1)))

        self._button(layout["start"], "START GAME", selected=True,
                     hovered=layout["start"].collidepoint(hover_pos or (-1, -1)))

        hint = self.font_small.render(
            "Keys: 1-4 level   left/right side   Enter start   Esc back   Q quit",
            True, config.COLOR_TEXT_DIM)
        self.screen.blit(hint, hint.get_rect(midtop=(self.width // 2, 700)))
        credit = self.font_small.render(
            "Track 1 - Minimax  |  engine and AI separated by choose_move(state)",
            True, (100, 118, 140))
        self.screen.blit(credit, credit.get_rect(midtop=(self.width // 2, 736)))
