import json
import os
from pathlib import Path

from .audio import Audio
from .content import ContentDb
from .anim import enemy_sprite, explosion_cells, player_sprite, powerup_sprite, star_sprite
from .grid import (
    C_BOSS,
    C_BRIGHT_CYAN,
    C_BRIGHT_GREEN,
    C_BRIGHT_MAGENTA,
    C_BRIGHT_RED,
    C_BRIGHT_WHITE,
    C_BRIGHT_YELLOW,
    C_BULLET,
    C_CYAN,
    C_DIM,
    C_ENEMY,
    C_GREEN,
    C_PLAYER,
    C_POWERUP,
    C_UI,
    C_WARN,
    C_YELLOW,
    PLAY_LEFT,
    PLAY_RIGHT,
    PLAY_TOP,
    PLAY_BOTTOM,
    PLAY_WIDTH,
    PLAYER_ROW,
    STATUS_TOP,
    TICK_RATE,
    Cell,
    ScreenBuffer,
    play_center_x,
    ticks,
)
from .cutscenes import draw_boss_intro_scene, draw_warp_scene
from .hud import draw_play_hud
from .sim import PlaySession

BOOT_LINES = [
    "ATZ", "OK", "ATDT 555-0142", "CONNECT 2400",
    "LOGIN: GUEST", "PASSWORD: ****",
    "WELCOME TO ASCII BBS v1.0", "LOADING DOOR GAME...",
]

SCORES_PATH = Path(os.environ.get("APPDATA", ".")) / "ascii-shooter" / "scores.json"


class Game:
    def __init__(self, mute=False):
        self.content = ContentDb()
        self.audio = Audio(mute)
        self.state = "boot"
        self.boot_t = 0
        self.boot_line = 0
        self.session = None
        self.current_level = 1
        self.final_score = 0
        self.continue_t = ticks(600)
        self.initials = ""
        self.scores = self._load_scores()
        self.game_over_t = 0

    def _load_scores(self):
        if SCORES_PATH.exists():
            try:
                return json.loads(SCORES_PATH.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pass
        return []

    def _save_scores(self):
        SCORES_PATH.parent.mkdir(parents=True, exist_ok=True)
        SCORES_PATH.write_text(json.dumps(self.scores[:10], indent=2), encoding="utf-8")

    def _qualifies(self, score):
        return len(self.scores) < 10 or score > min(s["score"] for s in self.scores)

    def start_level(self, n, lives=3, score=0, continues=3, loadout=None):
        cfg = self.content.level(n)
        if not cfg:
            return
        boss = self.content.boss(cfg["boss_id"])
        if not boss:
            return
        self.session = PlaySession(cfg, boss, lives, score, continues, loadout=loadout)
        self.current_level = n
        self.state = "playing"

    def tick(self, inp):
        if inp["mute"]:
            self.audio.toggle_mute()

        if self.state == "boot":
            return self._tick_boot(inp)
        if self.state == "title":
            return self._tick_title(inp)
        if self.state == "playing":
            return self._tick_play(inp)
        if self.state == "continue":
            return self._tick_continue(inp)
        if self.state == "game_over":
            return self._tick_game_over(inp)
        if self.state == "high_score":
            return self._tick_high_score(inp)
        if self.state == "victory":
            return self._tick_victory(inp)
        return ScreenBuffer()

    def _play_events(self, events):
        for ev in events:
            if ev == "boss_intro":
                self.audio.jingle("boss_intro")
            elif ev == "level_clear":
                self.audio.jingle("level_warp")
            else:
                self.audio.sfx(ev)

    def _tick_boot(self, inp):
        self.boot_t += 1
        if self.boot_t % ticks(20) == 0 and self.boot_line < len(BOOT_LINES):
            self.boot_line += 1
        if inp["confirm"] or (self.boot_line >= len(BOOT_LINES) and self.boot_t > ticks(120)):
            self.state = "title"
        return self._draw_boot()

    def _tick_title(self, inp):
        if inp["confirm"]:
            self.start_level(1)
        return self._draw_title()

    def _tick_play(self, inp):
        s = self.session
        if inp["pause"]:
            buf = self._draw_session()
            buf.draw_text(30, 11, "PAUSED", C_WARN)
            return buf
        if inp["quit"]:
            self.state = "title"
            self.session = None
            return self._draw_title()

        events = []
        if s.phase == "wave":
            events = s.tick_wave(inp)
        elif s.phase == "boss_intro":
            events = s.tick_boss_intro()
        elif s.phase in ("boss_fight", "boss_death"):
            events = s.tick_boss(inp)
        elif s.phase == "level_clear":
            if s.tick_level_clear():
                if s.level >= 10:
                    self.final_score = s.score
                    self.state = "victory"
                    self.session = None
                    self.audio.sfx("level_clear")
                    return self._draw_victory()
                self.start_level(
                    s.level + 1,
                    s.lives,
                    s.score,
                    s.continues_left,
                    loadout=s.snapshot_loadout(),
                )

        self._play_events(events)

        if self.session and self.session.lives <= 0:
            self.final_score = self.session.score
            self.continue_t = ticks(600)
            self.state = "continue"

        return self._draw_session()

    def _tick_continue(self, inp):
        self.continue_t -= 1
        s = self.session
        if inp.get("char") == "C" and s and s.continues_left > 0:
            s.continues_left -= 1
            s.lives = 3
            s.continue_penalty = True
            s.invuln = ticks(90)
            s.player_x = play_center_x()
            self.state = "playing"
            return self._draw_session()
        if self.continue_t <= 0 or inp["confirm"]:
            self.state = "game_over"
            self.game_over_t = 0
        return self._draw_continue()

    def _tick_game_over(self, inp):
        self.game_over_t += 1
        if inp["confirm"] or self.game_over_t > ticks(300):
            if self._qualifies(self.final_score):
                self.initials = ""
                self.state = "high_score"
            else:
                self.state = "title"
        return self._draw_game_over()

    def _tick_high_score(self, inp):
        if inp.get("char") and inp["char"].isalpha() and len(self.initials) < 3:
            self.initials += inp["char"]
        if len(self.initials) >= 3 or (inp["confirm"] and self.initials):
            while len(self.initials) < 3:
                self.initials += "A"
            self.scores.append({"initials": self.initials[:3], "score": self.final_score})
            self.scores.sort(key=lambda e: e["score"], reverse=True)
            self.scores = self.scores[:10]
            self._save_scores()
            self.state = "title"
        return self._draw_high_score()

    def _tick_victory(self, inp):
        if inp["confirm"]:
            if self._qualifies(self.final_score):
                self.initials = ""
                self.state = "high_score"
            else:
                self.state = "title"
        return self._draw_victory()

    @staticmethod
    def _hud_bar(buf):
        """No full-width rules — status is plain text only."""
        pass

    def _draw_boot(self):
        buf = ScreenBuffer()
        self._hud_bar(buf)
        buf.draw_text(2, 4, "ASCII BBS MODEM LINK", C_BRIGHT_CYAN)
        for i, line in enumerate(BOOT_LINES[: self.boot_line]):
            buf.draw_text(4, 8 + i, line, C_BRIGHT_GREEN)
        if self.boot_line >= len(BOOT_LINES):
            buf.draw_text(4, 20, "PRESS ENTER...", C_BRIGHT_YELLOW)
        return buf

    def _draw_title(self):
        buf = ScreenBuffer()
        self._hud_bar(buf)
        buf.draw_text(18, 5, "    ___   _____ _____", C_BRIGHT_GREEN)
        buf.draw_text(18, 6, "   / _ \\ / ____/ ____|", C_BRIGHT_GREEN)
        buf.draw_text(18, 7, "  | | | | |   | (___", C_BRIGHT_GREEN)
        buf.draw_text(18, 8, "  | |_| | |    \\___ \\", C_BRIGHT_GREEN)
        buf.draw_text(18, 9, "   \\___/ \\____|____/ ", C_BRIGHT_GREEN)
        buf.draw_text(22, 11, "TEXT SHOOTER", C_BRIGHT_YELLOW)
        buf.draw_text(20, 13, "PRESS ENTER TO START", C_BRIGHT_WHITE)
        buf.draw_text(8, 15, "ARROWS/A/D MOVE  SPACE FIRE  B BOMB  P PAUSE", C_CYAN)
        if self.scores:
            top = self.scores[0]
            buf.draw_text(18, 17, f"HIGH SCORE: {top['score']:08d} {top['initials']}", C_BRIGHT_MAGENTA)
        buf.draw_text(16, 22, "(C) 1994 BBS GAMES SIMULATED", C_DIM)
        return buf

    def _draw_session(self):
        buf = ScreenBuffer()
        self._hud_bar(buf)
        buf.draw_play_border()
        s = self.session
        if not s:
            return buf
        shake = s.shake
        at = s.anim_tick

        if s.phase in ("boss_intro", "level_clear"):
            for star in s.stars.stars:
                x = star["x"] + shake
                if PLAY_LEFT <= x <= PLAY_RIGHT:
                    ch, fg = star_sprite(star["layer"], star.get("tick", at))
                    buf.set(x, star["y"], Cell(ch, fg))
            draw_play_hud(buf, s)
            if s.phase == "boss_intro":
                draw_boss_intro_scene(buf, s)
                px = s.player_x + shake
                ch, fg = player_sprite(at, shield=s.shield > 0, invuln=s.invuln)
                if PLAY_LEFT <= px <= PLAY_RIGHT:
                    buf.set(px, PLAYER_ROW, Cell(ch, fg))
            else:
                draw_warp_scene(buf, s)
            return buf

        for star in s.stars.stars:
            x = star["x"] + shake
            if PLAY_LEFT <= x <= PLAY_RIGHT:
                ch, fg = star_sprite(star["layer"], star.get("tick", at))
                buf.set(x, star["y"], Cell(ch, fg))

        def _draw_entity(e, powerup_layer=False):
            if e["kind"] == "pow" and not powerup_layer:
                return
            if e["kind"] != "pow" and powerup_layer:
                return
            x = e["x"] + shake
            y = e["y"]
            if not (PLAY_TOP <= y <= PLAY_BOTTOM and PLAY_LEFT <= x <= PLAY_RIGHT):
                return
            if e["kind"] == "enemy":
                ch, fg = enemy_sprite(e["etype"], e["ttl"])
                buf.set(x, y, Cell(ch, fg))
            elif e["kind"] == "pb":
                trail = "|" if e["ttl"] % 8 < 4 else "!"
                buf.set(x, y, Cell(trail, C_BULLET))
            elif e["kind"] == "eb":
                ch = "'" if e["ttl"] % 6 < 3 else "."
                buf.set(x, y, Cell(ch, C_ENEMY))
            elif e["kind"] == "pow":
                ch, fg = powerup_sprite(e["pk"], e["ttl"])
                buf.set(x, y, Cell(ch, fg))
            elif e["kind"] == "obs":
                ch = "o" if e["ttl"] % 10 < 5 else "*"
                buf.set(x, y, Cell(ch, C_YELLOW if e["ttl"] % 10 < 5 else C_BRIGHT_YELLOW))
            elif e["kind"] == "fx":
                for fx, fy, ch, fg in explosion_cells(e.get("fx_t", 0), e["x"], e["y"]):
                    tx = fx + shake
                    if PLAY_LEFT <= tx <= PLAY_RIGHT and PLAY_TOP <= fy <= PLAY_BOTTOM:
                        buf.set(tx, fy, Cell(ch, fg))

        for e in s.entities:
            _draw_entity(e)
        for e in s.entities:
            _draw_entity(e, powerup_layer=True)

        if s.phase in ("boss_intro", "boss_fight", "boss_death"):
            boss = s.boss_cfg
            frame = s.boss_frame()
            if s.boss_anim == "hit":
                fg = C_BRIGHT_RED
            elif s.boss_anim == "attack":
                fg = C_BRIGHT_YELLOW
            else:
                fg = C_BOSS
            wp = boss["weak_point"]
            weak = ((wp["x"], wp["y"]), C_BRIGHT_MAGENTA)
            ax = max(0, s.boss_x + shake)
            buf.draw_art(ax, s.boss_y, frame, fg, weak=weak)

        px = s.player_x + shake
        ch, fg = player_sprite(at, shield=s.shield > 0, invuln=s.invuln)
        if PLAY_LEFT <= px <= PLAY_RIGHT:
            buf.set(px, PLAYER_ROW, Cell(ch, fg))
            if s.shield > 0:
                if px - 1 >= PLAY_LEFT:
                    buf.set(px - 1, PLAYER_ROW, Cell("[", C_BRIGHT_CYAN))
                if px + 1 <= PLAY_RIGHT:
                    buf.set(px + 1, PLAYER_ROW, Cell("]", C_BRIGHT_CYAN))
            elif at % 10 < 5:
                wing = ":" if at % 20 < 10 else "."
                if px - 1 >= PLAY_LEFT:
                    buf.set(px - 1, PLAYER_ROW, Cell(wing, C_DIM))
                if px + 1 <= PLAY_RIGHT:
                    buf.set(px + 1, PLAYER_ROW, Cell(wing, C_DIM))
            if PLAYER_ROW - 1 >= PLAY_TOP and at % 6 < 3:
                buf.set(px, PLAYER_ROW - 1, Cell("'", C_GREEN))

        draw_play_hud(buf, s)

        return buf

    def _draw_game_over(self):
        buf = ScreenBuffer()
        self._hud_bar(buf)
        buf.draw_text(28, 10, "GAME OVER", C_ENEMY)
        buf.draw_text(26, 12, f"SCORE: {self.final_score:08d}", C_UI)
        buf.draw_text(22, 14, "PRESS ENTER", C_DIM)
        return buf

    def _draw_continue(self):
        buf = self._draw_session()
        buf.draw_text(22, 10, "CONTINUE?", C_WARN)
        if self.session:
            s = self.session
            buf.draw_text(16, 12, f"PRESS C  ({s.continues_left})  SCORE: {s.score:08d}", C_UI)
        buf.draw_text(20, 14, f"TIME: {self.continue_t // TICK_RATE:02d}", C_WARN)
        return buf

    def _draw_high_score(self):
        buf = ScreenBuffer()
        self._hud_bar(buf)
        buf.draw_text(22, 10, "NEW HIGH SCORE!", C_WARN)
        buf.draw_text(24, 12, f"{self.final_score:08d}", C_UI)
        init = self.initials + "_" * (3 - len(self.initials))
        buf.draw_text(28, 14, init, C_UI)
        buf.draw_text(18, 16, "ENTER 3 INITIALS (A-Z)", C_DIM)
        return buf

    def _draw_victory(self):
        buf = ScreenBuffer()
        self._hud_bar(buf)
        buf.draw_text(24, 9, "VICTORY!", C_PLAYER)
        buf.draw_text(18, 11, "ALL SECTORS CLEARED", C_WARN)
        buf.draw_text(26, 13, f"{self.final_score:08d}", C_UI)
        buf.draw_text(20, 15, "PRESS ENTER", C_DIM)
        return buf
