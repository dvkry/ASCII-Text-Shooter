"""BBS-style ASCII animations — sparse glyphs, 16-color foreground only."""

from .grid import (
    C_BRIGHT_CYAN,
    C_BRIGHT_GREEN,
    C_BRIGHT_MAGENTA,
    C_BRIGHT_RED,
    C_BRIGHT_WHITE,
    C_BRIGHT_YELLOW,
    C_CYAN,
    C_DIM,
    C_ENEMY,
    C_GREEN,
    C_MAGENTA,
    C_PLAYER,
    C_POWERUP,
    C_RED,
    C_WARN,
    C_YELLOW,
)

FRAME_HOLD = 4


def frame_hold(base=FRAME_HOLD):
    from .grid import ticks

    return ticks(base)

ENEMY_COLOR = {
    "grunt": C_BRIGHT_RED,
    "weaver": C_BRIGHT_MAGENTA,
    "gunner": C_RED,
    "tank": C_YELLOW,
    "mine": C_BRIGHT_YELLOW,
}

ENEMY_FRAMES = {
    "grunt": [("V", None), ("v", None), ("\\", C_DIM), ("V", None)],
    "weaver": [("W", None), ("w", None), (">", None), ("<", None)],
    "gunner": [("M", None), ("m", None), ("M", C_WARN), ("m", None)],
    "tank": [("K", None), ("k", None), ("K", C_YELLOW), ("H", C_RED)],
    "mine": [("@", C_WARN), ("*", C_BRIGHT_RED), ("@", C_BRIGHT_YELLOW), ("!", C_BRIGHT_RED)],
}

PLAYER_FRAMES = [
    ("^", C_BRIGHT_GREEN),
    ("^", C_GREEN),
    ("^", C_BRIGHT_GREEN),
    ("^", C_GREEN),
]

POWERUP_FRAMES = {
    "gun": [("G", C_POWERUP), ("+", C_BRIGHT_MAGENTA), ("G", C_POWERUP), ("g", C_MAGENTA)],
    "shield": [("H", C_BRIGHT_CYAN), ("O", C_CYAN), ("H", C_BRIGHT_CYAN), ("o", C_CYAN)],
    "speed": [("S", C_BRIGHT_YELLOW), (">", C_YELLOW), ("S", C_BRIGHT_YELLOW), ("s", C_YELLOW)],
    "bomb": [("B", C_BRIGHT_RED), ("*", C_WARN), ("B", C_BRIGHT_RED), ("o", C_WARN)],
    "points": [("P", C_POWERUP), ("$", C_BRIGHT_YELLOW), ("P", C_POWERUP), ("c", C_MAGENTA)],
}

EXPLOSION_FRAMES = [
    [(0, 0, "*", C_BRIGHT_RED)],
    [(-1, 0, "\\", C_BRIGHT_YELLOW), (1, 0, "/", C_BRIGHT_YELLOW), (0, -1, "|", C_WARN)],
    [
        (-1, -1, "`", C_YELLOW),
        (1, -1, "'", C_YELLOW),
        (0, 0, "+", C_BRIGHT_RED),
        (0, 1, ".", C_DIM),
    ],
    [(0, 0, ".", C_DIM), (-1, 0, "'", C_CYAN), (1, 0, ",", C_CYAN)],
]

STAR_TWINKLE = {
    0: [(".", 1), ("'", 9), (".", 1), ("'", 9)],
    1: [(":", 3), (".", 11), (":", 3), ("+", 11)],
    2: [("*", 6), ("+", 14), ("*", 14), ("x", 6)],
}


def frame_index(tick, count, hold=None):
    if hold is None:
        hold = frame_hold()
    return (tick // hold) % count


def enemy_sprite(etype, tick, hit_flash=False):
    frames = ENEMY_FRAMES.get(etype, [("?", C_ENEMY)])
    i = frame_index(tick, len(frames))
    ch, fg = frames[i]
    if hit_flash and tick % 6 < 3:
        fg = C_BRIGHT_WHITE
    elif fg is None:
        fg = ENEMY_COLOR.get(etype, C_ENEMY)
    return ch, fg


def player_sprite(tick, shield=False, invuln=0):
    i = frame_index(tick, len(PLAYER_FRAMES), hold=frame_hold(8))
    ch, fg = PLAYER_FRAMES[i]
    if shield:
        fg = C_BRIGHT_CYAN if tick % 12 < 6 else C_BRIGHT_GREEN
    if invuln > 0:
        fg = C_BRIGHT_WHITE if tick % 4 < 2 else fg
    return ch, fg


def powerup_sprite(pk, tick):
    frames = POWERUP_FRAMES.get(pk, [("?", C_POWERUP)])
    i = frame_index(tick, len(frames))
    return frames[i]


def explosion_cells(tick, cx, cy):
    fi = min(len(EXPLOSION_FRAMES) - 1, tick // frame_hold())
    return [(cx + dx, cy + dy, ch, fg) for dx, dy, ch, fg in EXPLOSION_FRAMES[fi]]


def star_sprite(layer, tick):
    frames = STAR_TWINKLE.get(layer, [(".", 8)])
    i = frame_index(tick, len(frames), hold=frame_hold(8 + layer * 4))
    return frames[i]
