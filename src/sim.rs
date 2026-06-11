use crate::content::{BossConfig, EnemyWeights, LevelConfig};
use crate::entities::{
    EnemyKind, Entity, EntityKind, PowerupKind, Starfield,
};
use crate::grid::{chebyshev_dist, in_playfield, COLS, PLAY_BOTTOM, PLAY_TOP, PLAYER_ROW};
use rand::Rng;

pub struct PlaySession {
    pub level: u32,
    pub level_cfg: LevelConfig,
    pub boss_cfg: Option<BossConfig>,
    pub entities: Vec<Entity>,
    pub stars: Starfield,
    pub next_id: u32,
    pub player_x: i32,
    pub lives: u32,
    pub score: u32,
    pub bombs: u32,
    pub shield: u32,
    pub gun_tier: u32,
    pub speed_bonus: u32,
    pub combo: u32,
    pub combo_timer: u32,
    pub score_multiplier: u32,
    pub continue_penalty: bool,
    pub spawn_timer: u32,
    pub enemies_killed: u32,
    pub fire_cooldown: u32,
    pub bomb_cooldown: u32,
    pub move_cooldown: u32,
    pub invuln: u32,
    pub damage_taken: bool,
    pub phase: PlayPhase,
    pub boss_hp: i32,
    pub boss_anchor_x: i32,
    pub boss_anchor_y: i32,
    pub boss_dir: i32,
    pub boss_attack_timer: u32,
    pub boss_anim: BossAnim,
    pub boss_anim_timer: u32,
    pub boss_attack_idx: usize,
    pub intro_timer: u32,
    pub clear_timer: u32,
    pub shake_timer: u32,
    pub shake_offset: i32,
    pub message: String,
    pub continues_left: u32,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum PlayPhase {
    Wave,
    BossIntro,
    BossFight,
    BossDeath,
    LevelClear,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum BossAnim {
    Idle,
    Attack,
    Hit,
    Death,
}

#[derive(Clone, Copy, Debug)]
pub enum SimEvent {
    Shoot,
    EnemyHit,
    Explosion,
    Powerup,
    PlayerHit,
    BossHit,
    BossIntro,
    BossDeath,
    LevelClear,
}

impl PlaySession {
    pub fn new(level: u32, cfg: LevelConfig, boss: BossConfig, lives: u32, score: u32, continues: u32) -> Self {
        let stars = Starfield::new(cfg.star_speed);
        Self {
            level,
            level_cfg: cfg,
            boss_cfg: Some(boss),
            entities: Vec::new(),
            stars,
            next_id: 1,
            player_x: 40,
            lives,
            score,
            bombs: 3,
            shield: 0,
            gun_tier: 0,
            speed_bonus: 0,
            combo: 0,
            combo_timer: 0,
            score_multiplier: 1,
            continue_penalty: false,
            spawn_timer: 30,
            enemies_killed: 0,
            fire_cooldown: 0,
            bomb_cooldown: 0,
            move_cooldown: 0,
            invuln: 0,
            damage_taken: false,
            phase: PlayPhase::Wave,
            boss_hp: 0,
            boss_anchor_x: 33,
            boss_anchor_y: 6,
            boss_dir: 1,
            boss_attack_timer: 60,
            boss_anim: BossAnim::Idle,
            boss_anim_timer: 0,
            boss_attack_idx: 0,
            intro_timer: 0,
            clear_timer: 0,
            shake_timer: 0,
            shake_offset: 0,
            message: String::new(),
            continues_left: continues,
        }
    }

    fn alloc_id(&mut self) -> u32 {
        let id = self.next_id;
        self.next_id += 1;
        id
    }

    pub fn move_interval(&self) -> u32 {
        let base = 3u32;
        base.saturating_sub(self.speed_bonus).max(1)
    }

    pub fn fire_interval(&self) -> u32 {
        if self.gun_tier >= 2 {
            5
        } else {
            8
        }
    }

    pub fn tick_wave(
        &mut self,
        left: bool,
        right: bool,
        fire: bool,
        bomb_pressed: bool,
        rng: &mut impl Rng,
    ) -> Vec<SimEvent> {
        let mut events = Vec::new();
        self.stars.tick(self.level_cfg.star_speed);
        if self.shake_timer > 0 {
            self.shake_timer -= 1;
            self.shake_offset = if self.shake_timer % 2 == 0 { 1 } else { -1 };
        } else {
            self.shake_offset = 0;
        }

        if self.invuln > 0 {
            self.invuln -= 1;
        }
        if self.combo_timer > 0 {
            self.combo_timer -= 1;
        } else {
            self.combo = 0;
            self.score_multiplier = if self.continue_penalty { 1 } else { 1 };
        }

        if self.move_cooldown > 0 {
            self.move_cooldown -= 1;
        } else {
            if left && self.player_x > 1 {
                self.player_x -= 1;
                self.move_cooldown = self.move_interval();
            } else if right && self.player_x < (COLS as i32 - 2) {
                self.player_x += 1;
                self.move_cooldown = self.move_interval();
            }
        }

        if self.fire_cooldown > 0 {
            self.fire_cooldown -= 1;
        } else if fire {
            self.fire_cooldown = self.fire_interval();
            events.push(SimEvent::Shoot);
            self.spawn_bullet(self.player_x, PLAYER_ROW as i32 - 1, -2);
            if self.gun_tier >= 1 {
                if self.player_x > 1 {
                    self.spawn_bullet(self.player_x - 1, PLAYER_ROW as i32 - 1, -2);
                }
                if self.player_x < COLS as i32 - 2 {
                    self.spawn_bullet(self.player_x + 1, PLAYER_ROW as i32 - 1, -2);
                }
            }
        }

        if bomb_pressed && self.bombs > 0 && self.bomb_cooldown == 0 {
            self.bombs -= 1;
            self.bomb_cooldown = 90;
            self.shake_timer = 6;
            events.push(SimEvent::Explosion);
            self.bomb_burst(&mut events, rng);
        }
        if self.bomb_cooldown > 0 {
            self.bomb_cooldown -= 1;
        }

        if self.spawn_timer > 0 {
            self.spawn_timer -= 1;
        } else {
            let enemy_count = self
                .entities
                .iter()
                .filter(|e| matches!(e.kind, EntityKind::Enemy(_)))
                .count() as u32;
            if enemy_count < self.level_cfg.max_enemies {
                self.spawn_enemy(rng);
                self.spawn_timer = self.level_cfg.spawn_interval;
            }
        }

        self.update_entities(rng, &mut events);

        if self.enemies_killed >= self.level_cfg.wave_quota {
            let hostile = self.entities.iter().any(|e| {
                matches!(
                    e.kind,
                    EntityKind::Enemy(_) | EntityKind::EnemyBullet | EntityKind::Obstacle
                )
            });
            if !hostile {
                self.phase = PlayPhase::BossIntro;
                self.intro_timer = 180;
                if let Some(ref boss) = self.boss_cfg {
                    self.boss_hp = boss.hp;
                    self.boss_anchor_x = ((COLS as i32 - boss.width as i32) / 2).max(1);
                    self.message = boss.intro_taunt.clone();
                }
                events.push(SimEvent::BossIntro);
            }
        }

        events
    }

    fn spawn_bullet(&mut self, x: i32, y: i32, vy: i32) {
        let vy = if self.gun_tier >= 3 { -3 } else { vy };
        self.entities.push(Entity {
            id: self.alloc_id(),
            kind: EntityKind::PlayerBullet,
            x,
            y,
            hp: 1,
            vx: 0,
            vy,
            ttl: 60,
            phase: 0,
            data: 0,
        });
    }

    fn spawn_enemy(&mut self, rng: &mut impl Rng) {
        let kind = pick_enemy(&self.level_cfg.enemy_weights, rng);
        let x = rng.gen_range(2..(COLS as i32 - 2));
        self.entities.push(Entity {
            id: self.alloc_id(),
            kind: EntityKind::Enemy(kind),
            x,
            y: PLAY_TOP as i32,
            hp: kind.hp(),
            vx: if kind == EnemyKind::Weaver { 1 } else { 0 },
            vy: 1,
            ttl: 0,
            phase: rng.gen_range(0..100),
            data: if kind == EnemyKind::Mine { 120 } else { 0 },
        });

        if rng.gen::<f32>() < self.level_cfg.obstacle_density {
            self.entities.push(Entity {
                id: self.alloc_id(),
                kind: EntityKind::Obstacle,
                x: rng.gen_range(2..(COLS as i32 - 2)),
                y: PLAY_TOP as i32,
                hp: 2,
                vx: 0,
                vy: 1,
                ttl: 0,
                phase: 0,
                data: 0,
            });
        }
    }

    fn update_entities(&mut self, rng: &mut impl Rng, events: &mut Vec<SimEvent>) {
        let mut i = 0;
        while i < self.entities.len() {
            let kind = self.entities[i].kind;
            match kind {
                EntityKind::Enemy(k) => {
                    let phase = self.entities[i].phase;
                    if k == EnemyKind::Weaver {
                        let weave = ((phase + self.entities[i].ttl) % 40) as i32 - 20;
                        self.entities[i].vx = weave.signum();
                    }
                    if k == EnemyKind::Gunner {
                        if self.entities[i].ttl % 90 == 0 {
                            self.entities.push(Entity {
                                id: self.alloc_id(),
                                kind: EntityKind::EnemyBullet,
                                x: self.entities[i].x,
                                y: self.entities[i].y + 1,
                                hp: 1,
                                vx: 0,
                                vy: 2,
                                ttl: 80,
                                phase: 0,
                                data: 0,
                            });
                        }
                    }
                    if k == EnemyKind::Mine {
                        if self.entities[i].data > 0 {
                            self.entities[i].data -= 1;
                        } else {
                            self.explode_at(self.entities[i].x, self.entities[i].y, 2, events, rng, false);
                            self.entities.remove(i);
                            continue;
                        }
                    }
                }
                _ => {}
            }
            self.entities[i].x += self.entities[i].vx;
            self.entities[i].y += self.entities[i].vy;
            self.entities[i].ttl += 1;

            if self.entities[i].ttl > 500
                || self.entities[i].y > PLAY_BOTTOM as i32 + 2
                || self.entities[i].y < PLAY_TOP as i32 - 2
                || self.entities[i].x < 0
                || self.entities[i].x >= COLS as i32
            {
                if matches!(kind, EntityKind::Enemy(_)) {
                    // escaped
                }
                self.entities.remove(i);
                continue;
            }
            i += 1;
        }

        self.resolve_collisions(rng, events);
    }

    fn resolve_collisions(&mut self, rng: &mut impl Rng, events: &mut Vec<SimEvent>) {
        let px = self.player_x;
        let py = PLAYER_ROW as i32;

        let mut bullets_to_remove = Vec::new();
        let mut hits: Vec<(usize, i32)> = Vec::new();

        for (bi, b) in self.entities.iter().enumerate() {
            if !matches!(b.kind, EntityKind::PlayerBullet) {
                continue;
            }
            let mut cells = vec![(b.x, b.y)];
            if b.vy < 0 {
                for step in 1..=(-b.vy) {
                    cells.push((b.x, b.y - step));
                }
            } else if b.vy > 0 {
                for step in 1..=b.vy {
                    cells.push((b.x, b.y + step));
                }
            }
            for (ei, e) in self.entities.iter().enumerate() {
                if !cells.iter().any(|&(cx, cy)| cx == e.x && cy == e.y) {
                    continue;
                }
                match e.kind {
                    EntityKind::Enemy(k) => {
                        hits.push((ei, k.hp()));
                        bullets_to_remove.push(bi);
                        break;
                    }
                    EntityKind::Obstacle => {
                        hits.push((ei, 1));
                        bullets_to_remove.push(bi);
                        break;
                    }
                    _ => {}
                }
            }
        }

        bullets_to_remove.sort_unstable();
        bullets_to_remove.dedup();
        for idx in bullets_to_remove.into_iter().rev() {
            self.entities.remove(idx);
        }

        let mut enemy_damage: Vec<(usize, i32)> = Vec::new();
        for (ei, _) in hits {
            if let EntityKind::Enemy(k) = self.entities[ei].kind {
                enemy_damage.push((ei, 1));
                let _ = k;
            } else if self.entities[ei].kind == EntityKind::Obstacle {
                enemy_damage.push((ei, 1));
            }
        }

        for (ei, dmg) in enemy_damage {
            if ei >= self.entities.len() {
                continue;
            }
            self.entities[ei].hp -= dmg;
            if self.entities[ei].hp <= 0 {
                let pos = (self.entities[ei].x, self.entities[ei].y);
                let kind = self.entities[ei].kind;
                if let EntityKind::Enemy(k) = kind {
                    events.push(SimEvent::EnemyHit);
                    events.push(SimEvent::Explosion);
                    self.add_score(k.score());
                    self.enemies_killed += 1;
                    self.combo += 1;
                    self.combo_timer = 120;
                    self.score_multiplier = 1 + (self.combo / 3).min(4);
                    if rng.gen::<f32>() < self.level_cfg.powerup_drop_chance {
                        self.spawn_powerup(pos.0, pos.1, rng);
                    }
                    if k == EnemyKind::Mine {
                        self.explode_at(pos.0, pos.1, 2, events, rng, false);
                    }
                }
                self.spawn_fx(pos.0, pos.1);
                self.entities.remove(ei);
            }
        }

        // enemy bullets vs player
        if self.invuln == 0 {
            let mut eb_idx = None;
            for (i, e) in self.entities.iter().enumerate() {
                if matches!(e.kind, EntityKind::EnemyBullet) && e.x == px && e.y == py {
                    eb_idx = Some(i);
                    break;
                }
            }
            if let Some(i) = eb_idx {
                self.entities.remove(i);
                self.hurt_player(events);
            }
        }

        // enemy contact
        if self.invuln == 0 {
            let mut contact = None;
            for (i, e) in self.entities.iter().enumerate() {
                if e.x == px && e.y == py {
                    match e.kind {
                        EntityKind::Enemy(_) | EntityKind::Obstacle => contact = Some(i),
                        EntityKind::Powerup(pk) => {
                            self.apply_powerup(pk, events);
                            contact = Some(i);
                        }
                        _ => {}
                    }
                }
            }
            if let Some(i) = contact {
                let kind = self.entities[i].kind;
                if let EntityKind::Powerup(_) = kind {
                    self.entities.remove(i);
                } else {
                    self.entities.remove(i);
                    events.push(SimEvent::Explosion);
                    self.hurt_player(events);
                }
            }
        } else {
            for (i, e) in self.entities.iter().enumerate() {
                if e.x == px && e.y == py {
                    if let EntityKind::Powerup(pk) = e.kind {
                        let pk = pk;
                        self.apply_powerup(pk, events);
                        self.entities.remove(i);
                        break;
                    }
                }
            }
        }
    }

    fn hurt_player(&mut self, events: &mut Vec<SimEvent>) {
        events.push(SimEvent::PlayerHit);
        self.combo = 0;
        self.combo_timer = 0;
        self.damage_taken = true;
        if self.shield > 0 {
            self.shield -= 1;
        } else {
            self.lives = self.lives.saturating_sub(1);
        }
        self.invuln = 60;
        self.gun_tier = 0;
    }

    fn add_score(&mut self, base: u32) {
        let mult = self.score_multiplier;
        let pen = if self.continue_penalty { 75 } else { 100 };
        self.score += base * mult * pen / 100;
    }

    fn spawn_powerup(&mut self, x: i32, y: i32, rng: &mut impl Rng) {
        let pk = PowerupKind::random(rng);
        self.entities.push(Entity {
            id: self.alloc_id(),
            kind: EntityKind::Powerup(pk),
            x,
            y,
            hp: 1,
            vx: 0,
            vy: 1,
            ttl: 0,
            phase: 0,
            data: 0,
        });
    }

    fn apply_powerup(&mut self, pk: PowerupKind, events: &mut Vec<SimEvent>) {
        events.push(SimEvent::Powerup);
        match pk {
            PowerupKind::Gun => self.gun_tier = (self.gun_tier + 1).min(3),
            PowerupKind::Shield => self.shield = (self.shield + 3).min(9),
            PowerupKind::Speed => self.speed_bonus = (self.speed_bonus + 1).min(4),
            PowerupKind::Bomb => self.bombs = (self.bombs + 2).min(9),
            PowerupKind::Points => self.add_score(500),
        }
    }

    fn spawn_fx(&mut self, x: i32, y: i32) {
        self.entities.push(Entity {
            id: self.alloc_id(),
            kind: EntityKind::FxExplosion,
            x,
            y,
            hp: 0,
            vx: 0,
            vy: 0,
            ttl: 8,
            phase: 0,
            data: 0,
        });
    }

    fn explode_at(
        &mut self,
        cx: i32,
        cy: i32,
        radius: i32,
        events: &mut Vec<SimEvent>,
        rng: &mut impl Rng,
        half_score: bool,
    ) {
        events.push(SimEvent::Explosion);
        self.spawn_fx(cx, cy);
        let mut remove = Vec::new();
        for (i, e) in self.entities.iter().enumerate() {
            if chebyshev_dist(cx, cy, e.x, e.y) <= radius {
                match e.kind {
                    EntityKind::Enemy(k) => {
                        let pts = if half_score { k.score() / 2 } else { k.score() };
                        self.add_score(pts);
                        self.enemies_killed += 1;
                        remove.push(i);
                    }
                    EntityKind::Obstacle => remove.push(i),
                    _ => {}
                }
            }
        }
        for i in remove.into_iter().rev() {
            self.entities.remove(i);
        }
        let _ = rng;
    }

    fn bomb_burst(&mut self, events: &mut Vec<SimEvent>, rng: &mut impl Rng) {
        self.explode_at(self.player_x, PLAYER_ROW as i32 - 2, 2, events, rng, true);
        self.explode_at(self.player_x, PLAYER_ROW as i32 - 4, 2, events, rng, true);
        self.explode_at(self.player_x, PLAYER_ROW as i32 - 6, 2, events, rng, true);
    }

    pub fn tick_boss_intro(&mut self) -> Vec<SimEvent> {
        self.stars.tick(self.level_cfg.star_speed);
        if self.intro_timer > 0 {
            self.intro_timer -= 1;
        }
        if self.intro_timer == 0 {
            self.phase = PlayPhase::BossFight;
            self.boss_attack_timer = 60;
        }
        vec![]
    }

    pub fn tick_boss(
        &mut self,
        left: bool,
        right: bool,
        fire: bool,
        bomb_pressed: bool,
        rng: &mut impl Rng,
    ) -> Vec<SimEvent> {
        let mut events = Vec::new();
        self.stars.tick(self.level_cfg.star_speed);

        if self.move_cooldown > 0 {
            self.move_cooldown -= 1;
        } else {
            if left && self.player_x > 1 {
                self.player_x -= 1;
                self.move_cooldown = self.move_interval();
            } else if right && self.player_x < COLS as i32 - 2 {
                self.player_x += 1;
                self.move_cooldown = self.move_interval();
            }
        }

        if self.fire_cooldown > 0 {
            self.fire_cooldown -= 1;
        } else if fire {
            self.fire_cooldown = self.fire_interval();
            events.push(SimEvent::Shoot);
            self.spawn_bullet(self.player_x, PLAYER_ROW as i32 - 1, -2);
        }

        if bomb_pressed && self.bombs > 0 && self.bomb_cooldown == 0 {
            self.bombs -= 1;
            self.bomb_cooldown = 90;
            self.shake_timer = 6;
            events.push(SimEvent::Explosion);
            self.damage_boss(8, &mut events, rng);
        }
        if self.bomb_cooldown > 0 {
            self.bomb_cooldown -= 1;
        }

        if let Some(ref boss) = self.boss_cfg.clone() {
            if boss.attacks.contains(&"sweep".to_string()) || boss.move_speed > 0 {
                self.boss_anchor_x += self.boss_dir * boss.move_speed;
                if self.boss_anchor_x < 2 || self.boss_anchor_x + boss.width as i32 > COLS as i32 - 2 {
                    self.boss_dir = -self.boss_dir;
                }
            }

            if self.boss_attack_timer > 0 {
                self.boss_attack_timer -= 1;
            } else {
                self.boss_attack_timer = boss.attack_interval_ticks;
                let atk = &boss.attacks[self.boss_attack_idx % boss.attacks.len()];
                self.boss_attack_idx += 1;
                self.boss_anim = BossAnim::Attack;
                self.boss_anim_timer = 15;
                match atk.as_str() {
                    "spray" => {
                        for dx in [-1, 0, 1] {
                            self.entities.push(Entity {
                                id: self.alloc_id(),
                                kind: EntityKind::EnemyBullet,
                                x: self.boss_anchor_x + boss.width as i32 / 2 + dx,
                                y: self.boss_anchor_y + boss.height as i32,
                                hp: 1,
                                vx: dx,
                                vy: 2,
                                ttl: 100,
                                phase: 0,
                                data: 0,
                            });
                        }
                    }
                    "aimed" => {
                        let bx = self.boss_anchor_x + boss.width as i32 / 2;
                        let by = self.boss_anchor_y + boss.height as i32;
                        let dx = (self.player_x - bx).signum();
                        self.entities.push(Entity {
                            id: self.alloc_id(),
                            kind: EntityKind::EnemyBullet,
                            x: bx,
                            y: by,
                            hp: 1,
                            vx: dx,
                            vy: 2,
                            ttl: 100,
                            phase: 0,
                            data: 0,
                        });
                    }
                    "spawn" => {
                        for dx in [3i32, boss.width as i32 - 3] {
                            self.entities.push(Entity {
                                id: self.alloc_id(),
                                kind: EntityKind::Enemy(EnemyKind::Grunt),
                                x: self.boss_anchor_x + dx,
                                y: self.boss_anchor_y + boss.height as i32,
                                hp: 1,
                                vx: 0,
                                vy: 1,
                                ttl: 0,
                                phase: 0,
                                data: 0,
                            });
                        }
                    }
                    _ => {}
                }
            }
        }

        // bullet vs boss
        let boss_ref = self.boss_cfg.clone();
        if let Some(boss) = boss_ref {
            let wp = &boss.weak_point;
            let wp_char = boss.weak_point.char.chars().next().unwrap_or('O');
            let mut remove_bullets = Vec::new();
            for (bi, b) in self.entities.iter().enumerate() {
                if !matches!(b.kind, EntityKind::PlayerBullet) {
                    continue;
                }
                for dy in 0..boss.height {
                    let row = boss.frames.idle.get(dy).cloned().unwrap_or_default();
                    for (dx, ch) in row.chars().enumerate() {
                        if ch == ' ' {
                            continue;
                        }
                        let bx = self.boss_anchor_x + dx as i32;
                        let by = self.boss_anchor_y + dy as i32;
                        if b.x == bx && b.y == by {
                            let mut dmg = 1;
                            if dx == wp.x && dy == wp.y && ch == wp_char {
                                dmg = wp.damage_multiplier as i32;
                            }
                            remove_bullets.push(bi);
                            self.damage_boss(dmg, &mut events, rng);
                            self.boss_anim = BossAnim::Hit;
                            self.boss_anim_timer = 8;
                            break;
                        }
                    }
                }
            }
            for i in remove_bullets.into_iter().rev() {
                self.entities.remove(i);
            }
        }

        self.update_entities(rng, &mut events);

        if self.boss_hp <= 0 && self.phase == PlayPhase::BossFight {
            self.phase = PlayPhase::BossDeath;
            self.boss_anim = BossAnim::Death;
            self.boss_anim_timer = 120;
            if let Some(ref boss) = self.boss_cfg {
                self.add_score(boss.bonus_points);
            }
            events.push(SimEvent::BossDeath);
        }

        if self.boss_anim_timer > 0 {
            self.boss_anim_timer -= 1;
            if self.boss_anim_timer == 0 && self.boss_anim != BossAnim::Death {
                self.boss_anim = BossAnim::Idle;
            }
            if self.phase == PlayPhase::BossDeath && self.boss_anim_timer == 0 {
                self.phase = PlayPhase::LevelClear;
                self.clear_timer = 240;
                if !self.damage_taken {
                    self.add_score(self.level_cfg.perfect_clear_bonus);
                }
                events.push(SimEvent::LevelClear);
            }
        }

        events
    }

    fn damage_boss(&mut self, dmg: i32, events: &mut Vec<SimEvent>, _rng: &mut impl Rng) {
        self.boss_hp -= dmg;
        events.push(SimEvent::BossHit);
    }

    pub fn tick_level_clear(&mut self) -> bool {
        self.stars.tick([
            self.level_cfg.star_speed[0] + 2,
            self.level_cfg.star_speed[1] + 2,
            self.level_cfg.star_speed[2] + 2,
        ]);
        if self.clear_timer > 0 {
            self.clear_timer -= 1;
        }
        self.clear_timer == 0
    }

    pub fn boss_frame(&self) -> &[String] {
        let boss = self.boss_cfg.as_ref().unwrap();
        match self.boss_anim {
            BossAnim::Idle => &boss.frames.idle,
            BossAnim::Attack if !boss.frames.attack.is_empty() => &boss.frames.attack,
            BossAnim::Hit if !boss.frames.hit.is_empty() => &boss.frames.hit,
            BossAnim::Death if !boss.frames.death.is_empty() => &boss.frames.death,
            _ => &boss.frames.idle,
        }
    }
}

fn pick_enemy(weights: &EnemyWeights, rng: &mut impl Rng) -> EnemyKind {
    let total = weights.grunt + weights.weaver + weights.gunner + weights.tank + weights.mine;
    if total == 0 {
        return EnemyKind::Grunt;
    }
    let roll = rng.gen_range(0..total);
    let mut acc = 0;
    for (w, k) in [
        (weights.grunt, EnemyKind::Grunt),
        (weights.weaver, EnemyKind::Weaver),
        (weights.gunner, EnemyKind::Gunner),
        (weights.tank, EnemyKind::Tank),
        (weights.mine, EnemyKind::Mine),
    ] {
        acc += w;
        if roll < acc {
            return k;
        }
    }
    EnemyKind::Grunt
}
