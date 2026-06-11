COLS = 80
ROWS = 24
HUD_TOP = 2
PLAY_TOP = 2
PLAY_BOTTOM = 21
PLAYER_ROW = 21
STATUS_TOP = 22
BASE_TICK_RATE = 60
TICK_RATE = 120  # override via --fps in __main__


def ticks(n):
    """Map a duration tuned at 60 Hz to the active tick rate."""
    return max(1, round(n * TICK_RATE / BASE_TICK_RATE))


def tick_speed(v):
    """Scale per-tick float movement so real-time speed stays constant."""
    return v * BASE_TICK_RATE / TICK_RATE

# Narrow BBS-style play column (centered in 80-col terminal)
PLAY_WIDTH = 36
PLAY_LEFT = (COLS - PLAY_WIDTH) // 2  # 22
PLAY_RIGHT = PLAY_LEFT + PLAY_WIDTH - 1  # 57

# VGA 16-color palette — foreground indices only (see terminal._FG_SGR)
# Normal (0-7)
C_BLUE = 1
C_GREEN = 2
C_CYAN = 3
C_RED = 4
C_MAGENTA = 5
C_YELLOW = 6
C_UI = 7
C_DIM = 8
# Bright (8-15)
C_BRIGHT_BLUE = 9
C_BRIGHT_GREEN = 10
C_BRIGHT_CYAN = 11
C_BRIGHT_RED = 12
C_BRIGHT_MAGENTA = 13
C_BRIGHT_YELLOW = 14
C_BRIGHT_WHITE = 15

# Semantic aliases
C_PLAYER = C_BRIGHT_GREEN
C_SHIELD = C_BRIGHT_CYAN
C_ENEMY = C_BRIGHT_RED
C_BULLET = C_BRIGHT_YELLOW
C_POWERUP = C_BRIGHT_MAGENTA
C_WARN = C_BRIGHT_YELLOW
C_BOSS = C_BRIGHT_BLUE
C_BORDER = C_CYAN
C_STAR_NEAR = C_BLUE
C_STAR_MID = C_CYAN
C_STAR_FAR = C_YELLOW


def play_center_x():
    return PLAY_LEFT + PLAY_WIDTH // 2


def in_play_lane(x, y=None):
    if not (PLAY_LEFT <= x <= PLAY_RIGHT):
        return False
    if y is not None:
        return PLAY_TOP <= y <= PLAY_BOTTOM
    return True


def clamp_play_x(x):
    return max(PLAY_LEFT + 1, min(PLAY_RIGHT - 1, x))


def rand_play_x(rng):
    import random
    r = rng if hasattr(rng, "randint") else random
    return r.randint(PLAY_LEFT + 1, PLAY_RIGHT - 1)


class Cell:
    """Terminal cell: character + foreground color only."""

    __slots__ = ("ch", "fg")

    def __init__(self, ch=" ", fg=0):
        self.ch = ch
        self.fg = fg

    def __eq__(self, other):
        return self.ch == other.ch and self.fg == other.fg


class ScreenBuffer:
    def __init__(self):
        self.cells = [[Cell() for _ in range(COLS)] for _ in range(ROWS)]

    def set(self, x, y, cell):
        if 0 <= x < COLS and 0 <= y < ROWS:
            self.cells[y][x] = cell

    def draw_text(self, x, y, text, fg=C_UI):
        for i, ch in enumerate(text):
            cx = x + i
            if cx < COLS and y < ROWS:
                self.cells[y][cx] = Cell(ch, fg)

    def draw_art(self, ax, ay, rows, fg, weak=None):
        for dy, row in enumerate(rows):
            for dx, ch in enumerate(row):
                if ch == " ":
                    continue
                x, y = ax + dx, ay + dy
                if x < 0 or y < 0 or x >= COLS or y >= ROWS:
                    continue
                cell_fg = weak[1] if weak and dx == weak[0][0] and dy == weak[0][1] else fg
                self.set(x, y, Cell(ch, cell_fg))

    def draw_play_border(self):
        """Lane walls only — the one place we draw continuous rules."""
        for y in range(PLAY_TOP, PLAY_BOTTOM + 1):
            self.set(PLAY_LEFT - 1, y, Cell("|", C_BORDER))
            self.set(PLAY_RIGHT + 1, y, Cell("|", C_BORDER))
        for x in range(PLAY_LEFT - 1, PLAY_RIGHT + 2):
            self.set(x, PLAY_TOP - 1, Cell("-", C_BORDER))
            self.set(x, PLAY_BOTTOM + 1, Cell("-", C_BORDER))
        for cx, cy in (
            (PLAY_LEFT - 1, PLAY_TOP - 1),
            (PLAY_RIGHT + 1, PLAY_TOP - 1),
            (PLAY_LEFT - 1, PLAY_BOTTOM + 1),
            (PLAY_RIGHT + 1, PLAY_BOTTOM + 1),
        ):
            self.set(cx, cy, Cell("+", C_BRIGHT_BLUE))


def chebyshev(x1, y1, x2, y2):
    return max(abs(x1 - x2), abs(y1 - y2))
