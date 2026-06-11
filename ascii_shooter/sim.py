import math
import random

from .anim import FRAME_HOLD
from .grid import (
    BASE_TICK_RATE,
    COLS,
    PLAY_BOTTOM,
    PLAY_LEFT,
    PLAY_RIGHT,
    PLAY_TOP,
    PLAY_WIDTH,
    PLAYER_ROW,
    TICK_RATE,
    chebyshev,
    clamp_play_x,
    play_center_x,
    rand_play_x,
    tick_speed,
    ticks,
)

ENEMY_CHARS = {
    "grunt": ("V", 1, 100),
    "weaver": ("W", 1, 150),
    "gunner": ("M", 1, 200),
    "tank": ("K", 2, 300),
    "mine": ("@", 1, 250),
}

POWERUP_CHARS = {"gun": "G", "shield": "H", "speed": "S", "bomb": "B", "points": "P"}

# Sub-cell speeds per 60 Hz tick — apply tick_speed() when used
ENEMY_DROP = {
    "grunt": 0.032,
    "weaver": 0.034,
    "gunner": 0.030,
    "tank": 0.026,
    "mine": 0.048,
}
WEAVER_DRIFT = 0.06
OBS_DROP = 0.022
POWERUP_DROP = 0.028
BULLET_UP = 0.40
ENEMY_BULLET_DROP = 0.10
# Player drift per 60 Hz tick — slow base, faster with speed powerups (0..4)
_PLAYER_MOVE = (0.162, 0.130, 0.175, 0.240, 0.330)


def fx_duration():
    return ticks(5 * FRAME_HOLD)


class Starfield:
    SCROLL_THRESH = 100

    def __init__(self, speeds):
        self.speeds = speeds
        self.stars = []
        # Sparse parallax — each star scrolls on its own phase so layers don't pulse in sync
        counts = (6, 9, 12)
        for layer, count in enumerate(counts):
            for _ in range(count):
                self.stars.append(
                    {
                        "x": rand_play_x(random),
                        "y": random.randint(PLAY_TOP + 1, PLAY_BOTTOM - 1),
                        "layer": layer,
                        "tick": random.randint(0, 199),
                        "acc": random.randint(0, self.SCROLL_THRESH - 1),
                        "rate": random.uniform(0.82, 1.18),
                    }
                )

    def _layer_speed(self, speeds, layer):
        if layer < len(speeds):
            base = speeds[layer]
        else:
            base = speeds[-1] if speeds else 1
        return base * BASE_TICK_RATE / TICK_RATE

    def tick(self, speeds=None, anim_tick=0):
        speeds = speeds or self.speeds
        for s in self.stars:
            spd = self._layer_speed(speeds, s["layer"]) * s["rate"]
            s["acc"] += spd
            while s["acc"] >= self.SCROLL_THRESH:
                s["acc"] -= self.SCROLL_THRESH
                s["y"] += 1
                s["tick"] = anim_tick
                if s["y"] > PLAY_BOTTOM - 1:
                    s["y"] = PLAY_TOP + 1
                    s["x"] = rand_play_x(random)
                    s["acc"] = random.randint(0, self.SCROLL_THRESH // 2)


def pick_enemy(weights):
    total = sum(weights.values())
    if total <= 0:
        return "grunt"
    roll = random.randint(0, total - 1)
    acc = 0
    for name in ("grunt", "weaver", "gunner", "tank", "mine"):
        acc += weights.get(name, 0)
        if roll < acc:
            return name
    return "grunt"


class PlaySession:
    def __init__(self, level_cfg, boss_cfg, lives=3, score=0, continues=3, loadout=None):
        self.level_cfg = level_cfg
        self.boss_cfg = boss_cfg
        self.level = level_cfg["id"]
        self.entities = []
        self.stars = Starfield(level_cfg["star_speed"])
        self.nid = 1
        self.anim_tick = 0
        self.level_mult = 1.0 + (level_cfg["id"] - 1) * 0.04
        self.player_x = play_center_x()
        self.lives = lives
        self.score = score
        loadout = loadout or {}
        self.bombs = loadout.get("bombs", 3)
        self.shield = loadout.get("shield", 0)
        self.gun_tier = loadout.get("gun_tier", 0)
        self.speed_bonus = loadout.get("speed_bonus", 0)
        self.move_acc_x = 0.0
        self.combo = 0
        self.combo_timer = 0
        self.mult = 1
        self.continue_penalty = False
        self.spawn_timer = ticks(30)
        self.kills = 0
        self.fire_cd = 0
        self.bomb_cd = 0
        self.invuln = 0
        self.damage_taken = False
        self.phase = "wave"
        self.boss_hp = 0
        self.boss_x = 33
        self.boss_y = 6
        self.boss_dir = 1
        self.boss_atk_cd = ticks(60)
        self.boss_anim = "idle"
        self.boss_anim_t = 0
        self.boss_atk_i = 0
        self.intro_t = 0
        self.intro_total = 1
        self.clear_t = 0
        self.clear_total = 1
        self.shake_t = 0
        self.shake = 0
        self.message = ""
        self.continues_left = continues
        self.hud_prev = None
        self.hud_pulse = {}

    def snapshot_loadout(self):
        return {
            "gun_tier": self.gun_tier,
            "shield": self.shield,
            "bombs": self.bombs,
            "speed_bonus": self.speed_bonus,
        }

    def _level_speed(self):
        return self.level_mult * self.level_cfg.get("speed_multiplier", 1.0)

    @staticmethod
    def _step_acc(entity, axis, speed):
        key = f"acc_{axis}"
        entity[key] = entity.get(key, 0.0) + speed
        delta = 0
        while entity[key] >= 1.0:
            entity[key] -= 1.0
            delta += 1
        while entity[key] <= -1.0:
            entity[key] += 1.0
            delta -= 1
        return delta

    def fire_iv(self):
        return ticks(5 if self.gun_tier >= 2 else 8)

    def _id(self):
        i = self.nid
        self.nid += 1
        return i

    def add_score(self, base, half=False):
        mult = self.mult
        pen = 75 if self.continue_penalty else 100
        val = base * mult * pen // 100
        if half:
            val //= 2
        self.score += val

    def spawn_bullet(self, x, y):
        speed = tick_speed(BULLET_UP * (1.25 if self.gun_tier >= 3 else 1.0))
        self.entities.append(
            {
                "id": self._id(),
                "kind": "pb",
                "x": x,
                "y": y,
                "hp": 1,
                "drop": -speed,
                "drift": 0.0,
                "ttl": 0,
            }
        )

    def fire_player_weapons(self):
        self.spawn_bullet(self.player_x, PLAYER_ROW - 1)
        if self.gun_tier >= 1:
            if self.player_x > PLAY_LEFT + 1:
                self.spawn_bullet(self.player_x - 1, PLAYER_ROW - 1)
            if self.player_x < PLAY_RIGHT - 1:
                self.spawn_bullet(self.player_x + 1, PLAYER_ROW - 1)

    def spawn_enemy(self):
        name = pick_enemy(self.level_cfg["enemy_weights"])
        ch, hp, _ = ENEMY_CHARS[name]
        self.entities.append(
            {
                "id": self._id(),
                "kind": "enemy",
                "etype": name,
                "ch": ch,
                "x": rand_play_x(random),
                "y": PLAY_TOP + 1,
                "hp": hp,
                "drift": tick_speed(WEAVER_DRIFT) if name == "weaver" else 0.0,
                "drop": tick_speed(ENEMY_DROP[name] * self._level_speed()),
                "ttl": 0,
                "fuse": ticks(240) if name == "mine" else 0,
                "acc_y": 0.0,
                "acc_x": 0.0,
            }
        )
        if random.random() < self.level_cfg.get("obstacle_density", 0):
            self.entities.append(
                {
                    "id": self._id(),
                    "kind": "obs",
                    "x": rand_play_x(random),
                    "y": PLAY_TOP + 1,
                    "hp": 2,
                    "drop": tick_speed(OBS_DROP * self._level_speed()),
                    "ttl": 0,
                    "acc_y": 0.0,
                }
            )

    def spawn_powerup(self, x, y):
        kinds = ["gun", "shield", "speed", "bomb", "points"]
        k = random.choice(kinds)
        # Spawn just below the kill point so stray shots do not cover the pickup.
        y = min(PLAY_BOTTOM, y + 1)
        x = clamp_play_x(x)
        self.entities.append(
            {
                "id": self._id(),
                "kind": "pow",
                "pk": k,
                "x": x,
                "y": y,
                "drop": tick_speed(POWERUP_DROP * 0.75),
                "ttl": 0,
                "acc_y": 0.0,
            }
        )

    def spawn_fx(self, x, y):
        self.entities.append(
            {"id": self._id(), "kind": "fx", "x": x, "y": y, "ttl": 0, "fx_t": 0}
        )

    def hurt_player(self, events):
        events.append("player_hit")
        self.combo = 0
        self.combo_timer = 0
        self.damage_taken = True
        if self.shield > 0:
            self.shield -= 1
        else:
            self.lives -= 1
        self.invuln = ticks(60)

    def apply_powerup(self, pk, events):
        events.append("powerup")
        if pk == "gun":
            self.gun_tier = min(3, self.gun_tier + 1)
        elif pk == "shield":
            self.shield = min(9, self.shield + 3)
        elif pk == "speed":
            self.speed_bonus = min(4, self.speed_bonus + 1)
        elif pk == "bomb":
            self.bombs = min(9, self.bombs + 2)
        elif pk == "points":
            self.add_score(500)

    def explode_at(self, cx, cy, r, events, half=False):
        events.append("explosion")
        self.spawn_fx(cx, cy)
        remove = []
        for i, e in enumerate(self.entities):
            if chebyshev(cx, cy, e["x"], e["y"]) <= r:
                if e["kind"] == "enemy":
                    _, _, sc = ENEMY_CHARS[e["etype"]]
                    self.add_score(sc, half=half)
                    self.kills += 1
                    remove.append(i)
                elif e["kind"] == "obs":
                    remove.append(i)
        for i in reversed(remove):
            self.entities.pop(i)

    @staticmethod
    def _entity_cells(entity):
        return set(entity.get("path_cells", [(entity["x"], entity["y"])]))

    def _on_player_cell(self, entity):
        px, py = self.player_x, PLAYER_ROW
        for x, y in self._entity_cells(entity):
            if x == px and y == py:
                return True
        return entity["x"] == px and entity["y"] == py

    def _pickup_touches_player(self, entity):
        px, py = self.player_x, PLAYER_ROW
        for x, y in self._entity_cells(entity):
            if abs(x - px) <= 1 and abs(y - py) <= 1:
                return True
        return abs(entity["x"] - px) <= 1 and abs(entity["y"] - py) <= 1

    def _should_drop_powerup(self):
        chance = max(0.14, self.level_cfg.get("powerup_drop_chance", 0.12))
        if random.random() < chance:
            return True
        return self.kills > 0 and self.kills % 10 == 0

    def _move_rate(self):
        tier = min(self.speed_bonus, len(_PLAYER_MOVE) - 1)
        return tick_speed(_PLAYER_MOVE[tier])

    def _tick_timers(self):
        if self.invuln > 0:
            self.invuln -= 1
        if self.combo_timer > 0:
            self.combo_timer -= 1
        else:
            self.combo = 0
            self.mult = 1
        if self.shake_t > 0:
            self.shake_t -= 1
            self.shake = 1 if self.shake_t % 2 else -1
        else:
            self.shake = 0

    def _apply_move(self, inp):
        left = inp["left"]
        right = inp["right"]
        if left and right:
            return
        if not left and not right:
            self.move_acc_x = 0.0
            return
        rate = self._move_rate()
        if left:
            self.move_acc_x -= rate
        else:
            self.move_acc_x += rate
        while self.move_acc_x <= -1.0:
            if self.player_x > PLAY_LEFT + 1:
                self.player_x -= 1
                self.move_acc_x += 1.0
            else:
                self.move_acc_x = 0.0
                break
        while self.move_acc_x >= 1.0:
            if self.player_x < PLAY_RIGHT - 1:
                self.player_x += 1
                self.move_acc_x -= 1.0
            else:
                self.move_acc_x = 0.0
                break

    def _begin_boss_intro(self, events):
        self.phase = "boss_intro"
        self.intro_total = ticks(300)
        self.intro_t = self.intro_total
        self.boss_hp = self.boss_cfg["hp"]
        bw = self.boss_cfg["width"]
        self.boss_x = PLAY_LEFT + max(0, (PLAY_WIDTH - bw) // 2)
        self.message = self.boss_cfg.get("intro_taunt", "BOSS APPROACHING")
        # Stray shots / debris should not delay or obscure the boss
        self.entities = [
            e for e in self.entities if e["kind"] not in ("eb", "pb", "fx")
        ]
        events.append("boss_intro")

    def resolve_collisions(self, events):
        rm_bullets = set()
        rm_entities = set()

        i = 0
        while i < len(self.entities):
            e = self.entities[i]
            if e["kind"] == "pow" and self._pickup_touches_player(e):
                self.apply_powerup(e["pk"], events)
                self.entities.pop(i)
            else:
                i += 1

        for bi, b in enumerate(self.entities):
            if b["kind"] != "pb":
                continue
            bcells = self._entity_cells(b)
            for ei, e in enumerate(self.entities):
                if ei in rm_entities or bi in rm_bullets:
                    continue
                if e["kind"] not in ("enemy", "obs"):
                    continue
                if not (bcells & self._entity_cells(e)):
                    continue
                e["hp"] -= 1
                rm_bullets.add(bi)
                if e["hp"] <= 0:
                    if e["kind"] == "enemy":
                        events.append("enemy_hit")
                        events.append("explosion")
                        _, _, sc = ENEMY_CHARS[e["etype"]]
                        self.add_score(sc)
                        self.kills += 1
                        self.combo += 1
                        self.combo_timer = ticks(120)
                        self.mult = 1 + min(4, self.combo // 3)
                        if self._should_drop_powerup():
                            self.spawn_powerup(e["x"], e["y"])
                        if e["etype"] == "mine":
                            self.explode_at(e["x"], e["y"], 2, events)
                    self.spawn_fx(e["x"], e["y"])
                    rm_entities.add(ei)
                break
        for i in sorted(rm_bullets | rm_entities, reverse=True):
            if i < len(self.entities):
                self.entities.pop(i)

        if self.invuln == 0:
            for i, e in enumerate(list(self.entities)):
                if not self._on_player_cell(e):
                    continue
                if e["kind"] == "eb":
                    self.entities.pop(i)
                    self.hurt_player(events)
                    return
                if e["kind"] in ("enemy", "obs"):
                    self.entities.pop(i)
                    events.append("explosion")
                    self.hurt_player(events)
                    return

    def _move_entity(self, e):
        path = [(e["x"], e["y"])]
        if e["kind"] in ("enemy", "obs", "pow"):
            dy = self._step_acc(e, "y", e.get("drop", tick_speed(0.03)))
            if dy:
                e["y"] += dy
                path.append((e["x"], e["y"]))
            if e["kind"] == "enemy" and e.get("drift"):
                phase = math.sin((e["ttl"] + e["x"]) * 0.15)
                dx = self._step_acc(e, "x", e["drift"] * (1 if phase >= 0 else -1))
                if dx:
                    e["x"] = clamp_play_x(e["x"] + dx)
                    path.append((e["x"], e["y"]))
        elif e["kind"] == "pb":
            dy = self._step_acc(e, "y", e.get("drop", -tick_speed(BULLET_UP)))
            if dy:
                e["y"] += dy
                path.append((e["x"], e["y"]))
        elif e["kind"] == "eb":
            dy = self._step_acc(e, "y", e.get("drop", tick_speed(ENEMY_BULLET_DROP)))
            if dy:
                e["y"] += dy
                path.append((e["x"], e["y"]))
            drift = e.get("drift", 0.0)
            if drift:
                dx = self._step_acc(e, "x", abs(drift))
                if dx:
                    e["x"] = clamp_play_x(e["x"] + (1 if drift > 0 else -1))
                    path.append((e["x"], e["y"]))
        e["path_cells"] = path
        e["ttl"] += 1

    def update_entities(self, events):
        i = 0
        while i < len(self.entities):
            e = self.entities[i]
            if e["kind"] == "enemy":
                gunner_iv = ticks(150)
                if e["etype"] == "gunner" and e["ttl"] > 0 and gunner_iv and e["ttl"] % gunner_iv == 0:
                    self.entities.append(
                        {
                            "id": self._id(),
                            "kind": "eb",
                            "x": e["x"],
                            "y": e["y"] + 1,
                            "drift": 0.0,
                            "drop": tick_speed(ENEMY_BULLET_DROP * self._level_speed()),
                            "ttl": 0,
                            "acc_y": 0.0,
                            "acc_x": 0.0,
                        }
                    )
                if e["etype"] == "mine":
                    e["fuse"] -= 1
                    if e["fuse"] <= 0:
                        self.explode_at(e["x"], e["y"], 2, events)
                        self.entities.pop(i)
                        continue
            if e["kind"] == "fx":
                e["fx_t"] += 1
                if e["fx_t"] >= fx_duration():
                    self.entities.pop(i)
                    continue
                i += 1
                continue

            self._move_entity(e)

            if e["x"] < PLAY_LEFT or e["x"] > PLAY_RIGHT:
                if e["kind"] in ("pb", "eb", "enemy", "obs", "pow"):
                    self.entities.pop(i)
                    continue
            if e["y"] > PLAY_BOTTOM + 1 or e["y"] < PLAY_TOP:
                if e["kind"] in ("pb", "eb", "enemy", "obs", "pow"):
                    self.entities.pop(i)
                    continue
            i += 1
        self.resolve_collisions(events)

    def tick_wave(self, inp):
        events = []
        self.anim_tick += 1
        from .hud import tick_hud_pulses

        tick_hud_pulses(self)
        self.stars.tick(anim_tick=self.anim_tick)
        self._tick_timers()

        self._apply_move(inp)

        if self.fire_cd > 0:
            self.fire_cd -= 1
        elif inp["fire"]:
            self.fire_cd = self.fire_iv()
            events.append("shoot")
            self.fire_player_weapons()

        if inp["bomb"] and self.bombs > 0 and self.bomb_cd == 0:
            self.bombs -= 1
            self.bomb_cd = ticks(90)
            self.shake_t = ticks(6)
            for dy in (2, 4, 6):
                self.explode_at(self.player_x, PLAYER_ROW - dy, 2, events, half=True)
        if self.bomb_cd > 0:
            self.bomb_cd -= 1

        quota = self.level_cfg["wave_quota"]
        if self.kills < quota:
            if self.spawn_timer > 0:
                self.spawn_timer -= 1
            else:
                enemies = sum(1 for e in self.entities if e["kind"] == "enemy")
                if enemies < self.level_cfg["max_enemies"]:
                    self.spawn_enemy()
                    self.spawn_timer = ticks(self.level_cfg["spawn_interval"])

        self.update_entities(events)

        if self.kills >= quota and self.phase == "wave":
            if not any(e["kind"] in ("enemy", "obs") for e in self.entities):
                self._begin_boss_intro(events)
        return events

    def boss_frame(self):
        frames = self.boss_cfg["frames"]
        key = self.boss_anim if self.boss_anim in frames and frames[self.boss_anim] else "idle"
        return frames.get(key) or frames["idle"]

    def damage_boss(self, dmg, events, weak=False):
        if weak:
            dmg = int(dmg * self.boss_cfg["weak_point"].get("damage_multiplier", 2))
        self.boss_hp -= dmg
        events.append("boss_hit")
        self.boss_anim = "hit"
        self.boss_anim_t = ticks(8)

    def boss_bullets_vs_player(self, events):
        wp = self.boss_cfg["weak_point"]
        wch = wp["char"]
        frame = self.boss_frame()
        rm = []
        for bi, b in enumerate(self.entities):
            if b["kind"] != "pb":
                continue
            for dy, row in enumerate(frame):
                for dx, ch in enumerate(row):
                    if ch == " ":
                        continue
                    bx = self.boss_x + dx
                    by = self.boss_y + dy
                    if b["x"] == bx and b["y"] == by:
                        weak = dx == wp["x"] and dy == wp["y"] and ch == wch
                        rm.append(bi)
                        self.damage_boss(1, events, weak=weak)
        for i in sorted(set(rm), reverse=True):
            if i < len(self.entities):
                self.entities.pop(i)

    def tick_boss_intro(self):
        self.anim_tick += 1
        self.stars.tick(anim_tick=self.anim_tick)
        self._tick_timers()
        if self.intro_t > 0:
            self.intro_t -= 1
        if self.intro_t == 0:
            self.phase = "boss_fight"
            self.boss_atk_cd = ticks(60)
        return []

    def tick_boss(self, inp):
        events = []
        self.anim_tick += 1
        from .hud import tick_hud_pulses

        tick_hud_pulses(self)
        self.stars.tick(anim_tick=self.anim_tick)
        self._tick_timers()
        self._apply_move(inp)

        if self.fire_cd > 0:
            self.fire_cd -= 1
        elif inp["fire"]:
            self.fire_cd = self.fire_iv()
            events.append("shoot")
            self.fire_player_weapons()

        if inp["bomb"] and self.bombs > 0 and self.bomb_cd == 0:
            self.bombs -= 1
            self.bomb_cd = ticks(90)
            self.damage_boss(8, events)
            events.append("explosion")

        boss = self.boss_cfg
        if "sweep" in boss.get("attacks", []):
            self.boss_x += self.boss_dir * boss.get("move_speed", 1)
            if self.boss_x < PLAY_LEFT or self.boss_x + boss["width"] > PLAY_RIGHT + 1:
                self.boss_dir *= -1

        if self.boss_atk_cd > 0:
            self.boss_atk_cd -= 1
        else:
            attacks = boss.get("attacks", ["spray"])
            atk = attacks[self.boss_atk_i % len(attacks)]
            self.boss_atk_i += 1
            self.boss_atk_cd = ticks(boss.get("attack_interval_ticks", 90))
            self.boss_anim = "attack"
            self.boss_anim_t = ticks(15)
            cx = self.boss_x + boss["width"] // 2
            cy = self.boss_y + boss["height"]
            if atk == "spray":
                for dx in (-1, 0, 1):
                    self.entities.append(
                        {
                            "id": self._id(),
                            "kind": "eb",
                            "x": cx + dx,
                            "y": cy,
                            "drift": tick_speed(float(dx) * 0.08),
                            "drop": tick_speed(ENEMY_BULLET_DROP * self._level_speed()),
                            "ttl": 0,
                            "acc_y": 0.0,
                            "acc_x": 0.0,
                        }
                    )
            elif atk == "aimed":
                dx = (self.player_x - cx)
                dx = 0 if dx == 0 else (1 if dx > 0 else -1)
                self.entities.append(
                    {
                        "id": self._id(),
                        "kind": "eb",
                        "x": cx,
                        "y": cy,
                        "drift": tick_speed(float(dx) * 0.1),
                        "drop": ENEMY_BULLET_DROP * self._level_speed(),
                        "ttl": 0,
                        "acc_y": 0.0,
                        "acc_x": 0.0,
                    }
                )
            elif atk == "spawn":
                for dx in (3, boss["width"] - 3):
                    self.entities.append(
                        {
                            "id": self._id(),
                            "kind": "enemy",
                            "etype": "grunt",
                            "ch": "V",
                            "x": clamp_play_x(self.boss_x + dx),
                            "y": cy,
                            "hp": 1,
                            "drop": tick_speed(ENEMY_DROP["grunt"] * self._level_speed()),
                            "drift": 0.0,
                            "ttl": 0,
                            "fuse": 0,
                            "acc_y": 0.0,
                            "acc_x": 0.0,
                        }
                    )

        self.boss_bullets_vs_player(events)
        self.update_entities(events)

        if self.boss_hp <= 0 and self.phase == "boss_fight":
            self.phase = "boss_death"
            self.boss_anim = "death"
            self.boss_anim_t = ticks(120)
            self.add_score(boss["bonus_points"])
            events.append("explosion")

        if self.boss_anim_t > 0:
            self.boss_anim_t -= 1
            if self.boss_anim_t == 0 and self.boss_anim != "death":
                self.boss_anim = "idle"
            if self.phase == "boss_death" and self.boss_anim_t == 0:
                self.phase = "level_clear"
                self.clear_total = ticks(300)
                self.clear_t = self.clear_total
                if not self.damage_taken:
                    self.add_score(self.level_cfg["perfect_clear_bonus"])
                events.append("level_clear")

        return events

    def tick_level_clear(self):
        self.anim_tick += 1
        self._tick_timers()
        fast = [min(3, s + 1) for s in self.level_cfg["star_speed"]]
        self.stars.tick(fast, anim_tick=self.anim_tick)
        if self.clear_t > 0:
            self.clear_t -= 1
        return self.clear_t == 0
