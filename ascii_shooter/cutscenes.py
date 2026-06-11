"""ASCII cutscenes for boss approach and sector warp."""

from .grid import (
    C_BOSS,
    C_BRIGHT_CYAN,
    C_BRIGHT_GREEN,
    C_BRIGHT_MAGENTA,
    C_BRIGHT_RED,
    C_BRIGHT_WHITE,
    C_BRIGHT_YELLOW,
    C_CYAN,
    C_DIM,
    C_GREEN,
    C_UI,
    C_WARN,
    C_YELLOW,
    Cell,
    PLAY_BOTTOM,
    PLAY_LEFT,
    PLAY_RIGHT,
    PLAY_TOP,
    PLAY_WIDTH,
)


def _boss_silhouette(boss_cfg, tick):
    """Simple looming shape before full boss art appears."""
    w = boss_cfg["width"]
    lines = []
    for row in range(boss_cfg["height"]):
        if row == 0:
            lines.append(("+" + "=" * (w - 2) + "+")[:w].center(w))
        elif row == boss_cfg["height"] // 2:
            ch = "O" if tick % 16 < 8 else "o"
            mid = w // 2
            line = list(" " * w)
            if mid < w:
                line[mid] = ch
            lines.append("".join(line))
        elif row == boss_cfg["height"] - 1:
            lines.append(("\\" + "_" * (w - 2) + "/")[:w].center(w))
        else:
            lines.append(("|" + " " * (w - 2) + "|")[:w].center(w))
    return lines


def draw_boss_intro_scene(buf, s):
    at = s.anim_tick
    total = max(1, s.intro_total)
    progress = 1.0 - s.intro_t / total
    boss = s.boss_cfg
    bw = boss["width"]
    bh = boss["height"]

    # Radar sweep across the lane
    sweep_y = PLAY_TOP + (at // 3) % (PLAY_BOTTOM - PLAY_TOP)
    for x in range(PLAY_LEFT, PLAY_RIGHT + 1):
        buf.set(x, sweep_y, Cell("=", C_BRIGHT_CYAN))
        if sweep_y + 1 <= PLAY_BOTTOM:
            buf.set(x, sweep_y + 1, Cell(".", C_DIM))

    # Pulsing corner brackets
    bracket = "[" if at % 12 < 6 else "<"
    buf.set(PLAY_LEFT + 1, PLAY_TOP + 1, Cell(bracket, C_CYAN))
    buf.set(PLAY_RIGHT - 1, PLAY_TOP + 1, Cell("]" if bracket == "[" else ">", C_CYAN))

    if at % 18 < 9:
        warn = "!! BOSS APPROACHING !!"
        wx = PLAY_LEFT + max(0, (PLAY_WIDTH - len(warn)) // 2)
        buf.draw_text(wx, PLAY_TOP + 3, warn, C_BRIGHT_RED)

    # Boss descends from above the playfield
    target_y = s.boss_y
    start_y = PLAY_TOP - bh + 1
    ease = min(1.0, progress * 1.15)
    by = start_y + int((target_y - start_y) * ease)
    bx = s.boss_x

    if progress < 0.45:
        art = _boss_silhouette(boss, at)
        fg = C_DIM
    else:
        art = s.boss_frame()
        fg = C_BOSS
        if progress < 0.7 and at % 8 < 4:
            fg = C_BRIGHT_MAGENTA

    buf.draw_art(bx, by, art, fg)

    # Targeting reticle on player
    px = s.player_x
    if at % 14 < 7:
        for dx in (-1, 0, 1):
            cx = px + dx
            if PLAY_LEFT <= cx <= PLAY_RIGHT:
                buf.set(cx, PLAY_BOTTOM, Cell("+", C_BRIGHT_RED))

    if progress > 0.55 and s.message:
        msg = s.message[:PLAY_WIDTH]
        mx = PLAY_LEFT + max(0, (PLAY_WIDTH - len(msg)) // 2)
        fg = C_BRIGHT_YELLOW if at % 20 < 10 else C_WARN
        buf.draw_text(mx, PLAY_BOTTOM - 1, msg, fg)

    name = boss.get("name", "BOSS")[:PLAY_WIDTH]
    nx = PLAY_LEFT + max(0, (PLAY_WIDTH - len(name)) // 2)
    buf.draw_text(nx, PLAY_TOP + 5, name, C_BRIGHT_WHITE)


def draw_warp_scene(buf, s):
    at = s.anim_tick
    total = max(1, s.clear_total)
    progress = 1.0 - s.clear_t / total
    cx = PLAY_LEFT + PLAY_WIDTH // 2

    # Hyperspace streaks — faster as warp progresses
    speed = 2 + int(progress * 5)
    for layer in range(3):
        for i in range(14):
            x = PLAY_LEFT + (at * speed + i * 7 + layer * 11) % (PLAY_WIDTH + 1)
            if x > PLAY_RIGHT:
                continue
            for y in range(PLAY_TOP + layer, PLAY_BOTTOM + 1, 3):
                if (x + y + at) % 5 == 0:
                    ch = "|" if layer == 0 else ("-" if layer == 1 else ".")
                    fg = C_BRIGHT_CYAN if layer == 0 else (C_CYAN if layer == 1 else C_DIM)
                    buf.set(x, y, Cell(ch, fg))

    # Player ship surges forward
    ship_y = PLAY_TOP + 8 + int(progress * (PLAY_BOTTOM - PLAY_TOP - 10))
    ch = "^" if at % 8 < 4 else "A"
    buf.set(cx, ship_y, Cell(ch, C_BRIGHT_GREEN))
    if at % 6 < 3:
        buf.set(cx, min(PLAY_BOTTOM, ship_y + 1), Cell("|", C_GREEN))
        buf.set(cx, min(PLAY_BOTTOM, ship_y + 2), Cell("'", C_DIM))

    # Tunnel frame
    for y in range(PLAY_TOP, PLAY_BOTTOM + 1):
        pulse = (y + at) % 6 < 3
        buf.set(PLAY_LEFT, y, Cell("|", C_BRIGHT_CYAN if pulse else C_CYAN))
        buf.set(PLAY_RIGHT, y, Cell("|", C_BRIGHT_CYAN if pulse else C_CYAN))

    title = ">>> SECTOR CLEARED <<<"
    buf.draw_text(PLAY_LEFT + max(0, (PLAY_WIDTH - len(title)) // 2), PLAY_TOP + 2, title, C_BRIGHT_YELLOW)

    next_lv = min(10, s.level + 1)
    sub = f"WARP TO SECTOR {next_lv:02d}"
    if at % 24 < 12:
        buf.draw_text(
            PLAY_LEFT + max(0, (PLAY_WIDTH - len(sub)) // 2),
            PLAY_TOP + 5,
            sub,
            C_BRIGHT_MAGENTA,
        )

    bar_w = min(24, PLAY_WIDTH - 4)
    filled = int(bar_w * progress)
    bar = "[" + ("=" * filled) + (" " * (bar_w - filled)) + "]"
    buf.draw_text(PLAY_LEFT + 2, PLAY_BOTTOM - 2, bar[:PLAY_WIDTH], C_UI)
