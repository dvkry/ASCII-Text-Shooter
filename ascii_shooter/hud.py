"""Stacked labeled sidebar HUD — left of playfield, boxed ASCII visuals."""

from .grid import (
    ticks,
    C_BRIGHT_CYAN,
    C_BRIGHT_GREEN,
    C_BRIGHT_MAGENTA,
    C_BRIGHT_RED,
    C_BRIGHT_WHITE,
    C_BRIGHT_YELLOW,
    C_BORDER,
    C_CYAN,
    C_DIM,
    C_GREEN,
    C_RED,
    C_WARN,
    C_YELLOW,
    Cell,
    PLAY_TOP,
)

SIDEBAR_X = 0
BOX_W = 16
INNER_W = BOX_W - 2


def _blink(pulse_ticks, fast=False):
    if pulse_ticks <= 0:
        return False
    return (pulse_ticks // (2 if fast else 3)) % 2 == 0


def _fg_pulse(base, flash, pulse_ticks, fast=False):
    return flash if _blink(pulse_ticks, fast) else base


def tick_hud_pulses(session):
    snap = {
        "score": session.score,
        "lives": session.lives,
        "level": session.level,
        "shield": session.shield,
        "bombs": session.bombs,
        "gun_tier": session.gun_tier,
        "speed_bonus": session.speed_bonus,
        "mult": session.mult,
        "combo": session.combo,
        "kills": session.kills,
    }
    prev = session.hud_prev
    if prev is not None:
        p = session.hud_pulse
        if snap["score"] > prev["score"]:
            p["score"] = ticks(28)
            if snap["score"] - prev["score"] >= 250:
                p["score_big"] = ticks(40)
        if snap["lives"] < prev["lives"]:
            p["lives"] = ticks(55)
        if snap["level"] > prev["level"]:
            p["level"] = ticks(75)
        if snap["shield"] > prev["shield"]:
            p["shield"] = ticks(30)
        if snap["shield"] < prev["shield"]:
            p["shield_hit"] = ticks(25)
        if snap["bombs"] > prev["bombs"]:
            p["bombs"] = ticks(30)
        if snap["gun_tier"] > prev["gun_tier"]:
            p["gun"] = ticks(45)
        if snap["speed_bonus"] > prev["speed_bonus"]:
            p["speed"] = ticks(40)
        if snap["mult"] > prev["mult"]:
            p["combo"] = ticks(35)
        if snap["mult"] < prev["mult"]:
            p["combo_lost"] = ticks(22)
        if snap["kills"] > prev["kills"] and snap["kills"] % 5 == 0:
            p["kills"] = ticks(18)
    session.hud_prev = snap
    for key in list(session.hud_pulse):
        session.hud_pulse[key] -= 1
        if session.hud_pulse[key] <= 0:
            del session.hud_pulse[key]


def _panel_top(buf, x, y, title, pulse_key, pulses):
    label = f" {title} "
    dashes = BOX_W - 2 - len(label)
    left = dashes // 2
    right = dashes - left
    fg = C_CYAN
    if pulse_key and pulse_key in pulses:
        fg = _fg_pulse(C_CYAN, C_BRIGHT_WHITE, pulses[pulse_key], fast=True)
    buf.set(x, y, Cell("+", C_BORDER))
    for i in range(left):
        buf.set(x + 1 + i, y, Cell("-", C_BORDER))
    for i, ch in enumerate(label):
        buf.set(x + 1 + left + i, y, Cell(ch, fg))
    for i in range(right):
        buf.set(x + 1 + left + len(label) + i, y, Cell("-", C_BORDER))
    buf.set(x + BOX_W - 1, y, Cell("+", C_BORDER))


def _panel_row(buf, x, y, cells):
    """cells: list of (ch, fg) exactly INNER_W wide (padded with spaces)."""
    buf.set(x, y, Cell("|", C_BORDER))
    for i, (ch, fg) in enumerate(cells[:INNER_W]):
        buf.set(x + 1 + i, y, Cell(ch, fg))
    for i in range(len(cells), INNER_W):
        buf.set(x + 1 + i, y, Cell(" ", 0))
    buf.set(x + BOX_W - 1, y, Cell("|", C_BORDER))


def _center_cells(text, fg):
    text = text[:INNER_W].center(INNER_W)
    return [(ch, fg if ch != " " else 0) for ch in text]


def _lives_cells(s, pulses):
    slots = 5
    raw = []
    for i in range(slots):
        if i < s.lives:
            fg = (
                _fg_pulse(C_BRIGHT_GREEN, C_BRIGHT_YELLOW, pulses.get("lives", 0), fast=True)
                if "lives" in pulses
                else C_BRIGHT_GREEN
            )
            raw.append(("^", fg))
        else:
            ch = "x" if "lives" in pulses and i == s.lives else "."
            fg = C_RED if ch == "x" else C_DIM
            raw.append((ch, fg))
    spaced = []
    for i, pair in enumerate(raw):
        if i:
            spaced.append((" ", 0))
        spaced.append(pair)
    text = "".join(ch for ch, _ in spaced)
    pad = max(0, (INNER_W - len(text)) // 2)
    cells = [(" ", 0)] * pad + spaced
    cells += [(" ", 0)] * max(0, INNER_W - len(cells))
    return cells[:INNER_W]


def _gun_cells(tier, pulse):
    arts = [
        "      !         ",
        "     ! !        ",
        "    !!!!!       ",
        "   \\ | /       ",
    ]
    line = arts[min(3, tier)].strip().center(INNER_W)
    fg = _fg_pulse(C_BRIGHT_GREEN, C_BRIGHT_WHITE, pulse, fast=True) if pulse else C_BRIGHT_GREEN
    return _center_cells(line, fg)


def _bomb_cells(count, pulse):
    if count <= 0:
        return _center_cells("none", C_DIM)
    glyphs = []
    for i in range(5):
        if i >= count:
            glyphs.append(".")
        elif count >= 7:
            glyphs.append("@")
        elif count >= 4:
            glyphs.append("O")
        else:
            glyphs.append("o")
    line = " ".join(glyphs).center(INNER_W)
    fg = _fg_pulse(C_WARN, C_BRIGHT_YELLOW, pulse, fast=True) if pulse else C_WARN
    return _center_cells(line, fg)


def _shield_cells(count, sh_pulse, sh_hit):
    if count <= 0:
        return _center_cells("( none )", C_DIM)
    rings = min(5, count)
    line = ("(" + "O" * rings + "." * (5 - rings) + ")").center(INNER_W)
    if sh_hit > 0:
        fg = _fg_pulse(C_DIM, C_BRIGHT_RED, sh_hit, fast=True)
    elif sh_pulse > 0:
        fg = _fg_pulse(C_BRIGHT_CYAN, C_BRIGHT_WHITE, sh_pulse)
    else:
        fg = C_BRIGHT_CYAN
    return _center_cells(line, fg)


def _speed_cells(bonus, pulse):
    if bonus <= 0:
        return _center_cells("> . . .", C_DIM)
    parts = [">"] * min(4, bonus) + ["."] * max(0, 4 - bonus)
    line = " ".join(parts).center(INNER_W)
    fg = _fg_pulse(C_YELLOW, C_BRIGHT_YELLOW, pulse, fast=True) if pulse else C_YELLOW
    return _center_cells(line, fg)


def _draw_panel(buf, x, y, title, cells, pulse_key, pulses):
    _panel_top(buf, x, y, title, pulse_key, pulses)
    _panel_row(buf, x, y + 1, cells)
    return y + 2


def _mission_panel(s, pulses):
    if s.phase == "level_clear":
        return "WARP", _center_cells("NEXT SECTOR", C_BRIGHT_YELLOW), None
    if s.phase in ("boss_intro", "boss_fight", "boss_death"):
        name = s.boss_cfg.get("name", "BOSS")[:INNER_W]
        fg = C_BRIGHT_MAGENTA if s.phase == "boss_intro" else C_BRIGHT_RED
        return "BOSS", _center_cells(name, fg), "level"
    name = s.level_cfg.get("name", "???")[:INNER_W]
    fg = (
        _fg_pulse(C_BRIGHT_YELLOW, C_BRIGHT_WHITE, pulses.get("level", 0), fast=True)
        if "level" in pulses
        else C_BRIGHT_YELLOW
    )
    return "MISSION", _center_cells(name, fg), "level"


def _status_panel(s, pulses):
    if s.phase in ("boss_fight", "boss_death"):
        hp = max(0, s.boss_hp)
        max_hp = max(1, s.boss_cfg["hp"])
        bar_w = INNER_W - 4
        filled = (hp * bar_w) // max_hp
        bar = "[" + ("=" * filled + "." * (bar_w - filled)) + "]"
        return "BOSS HP", _center_cells(bar[:INNER_W], C_BRIGHT_RED), None
    if s.phase == "boss_intro":
        return "STATUS", _center_cells("INCOMING...", C_WARN), None

    quota = s.level_cfg["wave_quota"]
    if s.kills >= quota:
        line = f"CLEAR {s.kills}/{quota}"
        fg = C_BRIGHT_GREEN
    else:
        line = f"KILLS {s.kills}/{quota}"
        fg = C_GREEN if s.kills >= quota else C_CYAN
        if pulses.get("kills", 0) and _blink(pulses["kills"]):
            fg = C_BRIGHT_WHITE
    return "WAVE", _center_cells(line[:INNER_W], fg), "kills"


def draw_play_hud(buf, s):
    """Stacked labeled panels along the left edge of the play area."""
    p = s.hud_pulse
    at = s.anim_tick
    x = SIDEBAR_X
    y = PLAY_TOP

    m_title, m_cells, m_pulse = _mission_panel(s, p)
    y = _draw_panel(buf, x, y, m_title, m_cells, m_pulse, p)

    st_title, st_cells, st_pulse = _status_panel(s, p)
    y = _draw_panel(buf, x, y, st_title, st_cells, st_pulse, p)

    y = _draw_panel(buf, x, y, "LIVES", _lives_cells(s, p), "lives", p)

    score_s = f"{s.score:08d}"
    big = p.get("score_big", 0)
    sp = p.get("score", 0)
    score_fg = C_BRIGHT_WHITE
    if big > 0:
        score_fg = C_BRIGHT_MAGENTA if at % 2 else C_BRIGHT_YELLOW
    elif sp > 0:
        score_fg = _fg_pulse(C_BRIGHT_WHITE, C_BRIGHT_YELLOW, sp)
    y = _draw_panel(buf, x, y, "SCORE", _center_cells(score_s, score_fg), "score", p)

    y = _draw_panel(
        buf, x, y, "GUN", _gun_cells(s.gun_tier, p.get("gun", 0)), "gun", p
    )

    y = _draw_panel(
        buf,
        x,
        y,
        "SHIELD",
        _shield_cells(s.shield, p.get("shield", 0), p.get("shield_hit", 0)),
        "shield",
        p,
    )

    y = _draw_panel(
        buf, x, y, "BOMBS", _bomb_cells(s.bombs, p.get("bombs", 0)), "bombs", p
    )

    y = _draw_panel(
        buf, x, y, "SPEED", _speed_cells(s.speed_bonus, p.get("speed", 0)), "speed", p
    )

    if s.mult > 1 or "combo" in p or "combo_lost" in p:
        if y + 2 <= 20:
            if "combo_lost" in p:
                combo_fg = _fg_pulse(C_DIM, C_RED, p["combo_lost"], fast=True)
                combo_text = "x1 LOST"
            else:
                combo_fg = _fg_pulse(C_BRIGHT_MAGENTA, C_BRIGHT_WHITE, p.get("combo", 0), fast=True)
                combo_text = f"x{s.mult} CHAIN"
            _draw_panel(buf, x, y, "COMBO", _center_cells(combo_text, combo_fg), "combo", p)
