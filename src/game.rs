use crate::audio::{AudioCommand, AudioHandle, SfxKind};
use crate::content::ContentDb;
use crate::entities::{EnemyKind, EntityKind, PowerupKind};
use crate::grid::{Cell, ScreenBuffer, COLS, PLAY_BOTTOM, PLAY_TOP, PLAYER_ROW, ROWS, STATUS_TOP};
use crate::input::{poll_input, InputState};
use crate::persist::{HighScoreEntry, ScoreStore};
use crate::render::fill_hud_bar;
use crate::sim::{PlayPhase, PlaySession, SimEvent};
use rand::Rng;
use std::time::{Duration, Instant};

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum GameState {
    Boot,
    Title,
    Playing,
    Paused,
    GameOver,
    ContinuePrompt,
    HighScoreEntry,
    Victory,
}

pub struct Game {
    pub state: GameState,
    pub content: ContentDb,
    pub scores: ScoreStore,
    pub audio: AudioHandle,
    pub mute: bool,
    pub boot_timer: u32,
    pub boot_line: usize,
    pub title_timer: u32,
    pub session: Option<PlaySession>,
    pub current_level: u32,
    pub game_over_timer: u32,
    pub continue_timer: u32,
    pub initials: String,
    pub final_score: u32,
    pub paused: bool,
}

const BOOT_LINES: &[&str] = &[
    "ATZ",
    "OK",
    "ATDT 555-0142",
    "CONNECT 2400",
    "LOGIN: GUEST",
    "PASSWORD: ****",
    "WELCOME TO ASCII BBS v1.0",
    "LOADING DOOR GAME...",
];

impl Game {
    pub fn new(audio: AudioHandle, mute: bool) -> Self {
        Self {
            state: GameState::Boot,
            content: ContentDb::load(),
            scores: ScoreStore::load(),
            audio,
            mute,
            boot_timer: 0,
            boot_line: 0,
            title_timer: 0,
            session: None,
            current_level: 1,
            game_over_timer: 0,
            continue_timer: 600,
            initials: String::new(),
            final_score: 0,
            paused: false,
        }
    }

    pub fn tick(&mut self, input: &InputState, rng: &mut impl Rng) -> ScreenBuffer {
        if input.mute {
            self.mute = !self.mute;
            self.audio.send(AudioCommand::SetMute(self.mute));
        }

        match self.state {
            GameState::Boot => self.tick_boot(input),
            GameState::Title => self.tick_title(input),
            GameState::Playing | GameState::Paused => self.tick_playing(input, rng),
            GameState::GameOver => self.tick_game_over(input),
            GameState::ContinuePrompt => self.tick_continue(input),
            GameState::HighScoreEntry => self.tick_high_score(input),
            GameState::Victory => self.tick_victory(input),
        }
    }

    fn tick_boot(&mut self, input: &InputState) -> ScreenBuffer {
        self.boot_timer += 1;
        if self.boot_timer % 20 == 0 && self.boot_line < BOOT_LINES.len() {
            self.boot_line += 1;
        }
        if input.confirm || self.boot_line >= BOOT_LINES.len() && self.boot_timer > 120 {
            self.state = GameState::Title;
            self.audio.send(AudioCommand::PlayMusic(0));
        }
        self.draw_boot()
    }

    fn tick_title(&mut self, input: &InputState) -> ScreenBuffer {
        self.title_timer += 1;
        if input.confirm {
            self.start_level(1, 3, 0, 3);
        }
        self.draw_title()
    }

    fn start_level(&mut self, level: u32, lives: u32, score: u32, continues: u32) {
        if let (Some(cfg), Some(boss)) = (
            self.content.level(level).cloned(),
            self.content
                .level(level)
                .and_then(|l| self.content.boss(&l.boss_id).cloned()),
        ) {
            self.current_level = level;
            self.session = Some(PlaySession::new(level, cfg, boss, lives, score, continues));
            self.state = GameState::Playing;
            self.paused = false;
            let track = match level {
                1..=2 => 0,
                3..=4 => 1,
                5..=6 => 2,
                7..=8 => 3,
                _ => 4,
            };
            self.audio.send(AudioCommand::PlayMusic(track));
        }
    }

    fn tick_playing(&mut self, input: &InputState, rng: &mut impl Rng) -> ScreenBuffer {
        if input.pause {
            self.paused = !self.paused;
        }
        if input.quit {
            self.state = GameState::Title;
            self.session = None;
            return self.draw_title();
        }

        if self.paused {
            let mut buf = self.draw_session(false);
            buf.draw_text(28, 11, "--- PAUSED ---", 14, 0);
            return buf;
        }

        let events = {
            let session = self.session.as_mut().unwrap();
            match session.phase {
                PlayPhase::Wave => session.tick_wave(input.left, input.right, input.fire, input.bomb, rng),
                PlayPhase::BossIntro => session.tick_boss_intro(),
                PlayPhase::BossFight | PlayPhase::BossDeath => {
                    session.tick_boss(input.left, input.right, input.fire, input.bomb, rng)
                }
                PlayPhase::LevelClear => {
                    if session.tick_level_clear() {
                        let level = session.level;
                        let score = session.score;
                        let lives = session.lives;
                        let continues = session.continues_left;
                        if level >= 10 {
                            self.final_score = score;
                            self.state = GameState::Victory;
                            self.session = None;
                            self.audio.send(AudioCommand::PlaySfx(SfxKind::LevelClear));
                            return self.draw_victory();
                        } else {
                            self.start_level(level + 1, lives, score, continues);
                        }
                    }
                    vec![]
                }
            }
        };

        for ev in events {
            self.handle_sim_event(ev);
        }

        if let Some(session) = &self.session {
            if session.lives == 0 {
                self.final_score = session.score;
                self.continue_timer = 600;
                self.state = GameState::ContinuePrompt;
            }
        }

        self.draw_session(true)
    }

    fn handle_sim_event(&mut self, ev: SimEvent) {
        match ev {
            SimEvent::Shoot => self.audio.send(AudioCommand::PlaySfx(SfxKind::Shoot)),
            SimEvent::EnemyHit => self.audio.send(AudioCommand::PlaySfx(SfxKind::EnemyHit)),
            SimEvent::Explosion => self.audio.send(AudioCommand::PlaySfx(SfxKind::Explosion)),
            SimEvent::Powerup => self.audio.send(AudioCommand::PlaySfx(SfxKind::Powerup)),
            SimEvent::PlayerHit => self.audio.send(AudioCommand::PlaySfx(SfxKind::PlayerHit)),
            SimEvent::BossHit => self.audio.send(AudioCommand::PlaySfx(SfxKind::BossHit)),
            SimEvent::BossIntro => self.audio.send(AudioCommand::PlaySfx(SfxKind::BossIntro)),
            SimEvent::BossDeath => self.audio.send(AudioCommand::PlaySfx(SfxKind::Explosion)),
            SimEvent::LevelClear => self.audio.send(AudioCommand::PlaySfx(SfxKind::LevelClear)),
        }
    }

    fn tick_game_over(&mut self, input: &InputState) -> ScreenBuffer {
        self.game_over_timer += 1;
        if input.confirm || self.game_over_timer > 300 {
            if self.scores.qualifies(self.final_score) {
                self.initials.clear();
                self.state = GameState::HighScoreEntry;
            } else {
                self.state = GameState::Title;
            }
        }
        self.draw_game_over()
    }

    fn tick_continue(&mut self, input: &InputState) -> ScreenBuffer {
        self.continue_timer = self.continue_timer.saturating_sub(1);
        if let Some(ref mut s) = self.session {
            if input.char_input == Some('C') && s.continues_left > 0 {
                s.continues_left -= 1;
                s.lives = 3;
                s.continue_penalty = true;
                s.invuln = 90;
                s.player_x = 40;
                self.state = GameState::Playing;
                return self.draw_session(true);
            }
        }
        if self.continue_timer == 0 || input.confirm {
            self.state = GameState::GameOver;
            self.game_over_timer = 0;
        }
        self.draw_continue()
    }

    fn tick_high_score(&mut self, input: &InputState) -> ScreenBuffer {
        if let Some(c) = input.char_input {
            if self.initials.len() < 3 && c.is_ascii_alphabetic() {
                self.initials.push(c);
            }
        }
        if self.initials.len() >= 3 || (input.confirm && !self.initials.is_empty()) {
            while self.initials.len() < 3 {
                self.initials.push('A');
            }
            self.scores.insert(HighScoreEntry {
                initials: self.initials.chars().take(3).collect(),
                score: self.final_score,
            });
            self.scores.save();
            self.state = GameState::Title;
        }
        self.draw_high_score_entry()
    }

    fn tick_victory(&mut self, input: &InputState) -> ScreenBuffer {
        if input.confirm {
            if self.scores.qualifies(self.final_score) {
                self.initials.clear();
                self.state = GameState::HighScoreEntry;
            } else {
                self.state = GameState::Title;
            }
        }
        self.draw_victory()
    }

    fn draw_boot(&self) -> ScreenBuffer {
        let mut buf = ScreenBuffer::new();
        fill_hud_bar(&mut buf);
        buf.draw_text(2, 4, "ASCII BBS MODEM LINK", 15, 0);
        for (i, line) in BOOT_LINES.iter().enumerate().take(self.boot_line) {
            buf.draw_text(4, 8 + i, line, 10, 0);
        }
        if self.boot_line >= BOOT_LINES.len() {
            buf.draw_text(4, 20, "PRESS ENTER...", 14, 0);
        }
        buf
    }

    fn draw_title(&self) -> ScreenBuffer {
        let mut buf = ScreenBuffer::new();
        fill_hud_bar(&mut buf);
        let logo = [
            "    _   ___ ____ ____ _   _   ____ _   _ ____ _____  ",
            "   / \\ / |_ _/ ___/ ___| | | | / ___| | | / ___| ____| ",
            "  / _ \\ | || |\\___ \\___ \\| |_| | |  _| |_| \\___ \\|  _|  ",
            " / ___ \\| || | ___) |__) |  _  | |_| |  _  |___) | |___ ",
            "/_/   \\_\\_| ||____/____/|_| |_|\\____|_| |_|____/|_____|",
        ];
        for (i, row) in logo.iter().enumerate() {
            buf.draw_text(0, 4 + i, row, 10, 0);
        }
        buf.draw_text(22, 12, "TEXT SHOOTER", 14, 0);
        buf.draw_text(20, 14, "PRESS ENTER TO START", 15, 0);
        buf.draw_text(10, 16, "ARROWS/A/D MOVE  SPACE FIRE  B BOMB", 7, 0);
        buf.draw_text(10, 17, "P PAUSE  M MUTE  Q QUIT TO TITLE", 7, 0);
        if let Some(top) = self.scores.top() {
            buf.draw_text(
                20,
                19,
                &format!("HIGH SCORE: {:06} {}", top.score, top.initials),
                6,
                0,
            );
        }
        buf.draw_text(18, 22, "(C) 1994 BBS GAMES SIMULATED", 8, 0);
        buf
    }

    fn draw_session(&self, animate: bool) -> ScreenBuffer {
        let mut buf = ScreenBuffer::new();
        fill_hud_bar(&mut buf);
        let session = match &self.session {
            Some(s) => s,
            None => return buf,
        };

        let shake = if animate { session.shake_offset } else { 0 };

        // stars
        for star in &session.stars.stars {
            let sx = (star.x as i32 + shake) as usize;
            if sx < COLS {
                buf.set(sx, star.y, Cell::new(star.ch, star.fg, 0));
            }
        }

        for e in &session.entities {
            let ex = (e.x + shake) as usize;
            let ey = e.y as usize;
            if !animate {
                continue;
            }
            let (ch, fg) = match e.kind {
                EntityKind::Enemy(k) => (k.char(), k.color()),
                EntityKind::PlayerBullet => ('!', 2),
                EntityKind::EnemyBullet => ('o', 4),
                EntityKind::Powerup(p) => (p.letter(), 5),
                EntityKind::Obstacle => ('#', 8),
                EntityKind::FxExplosion => {
                    let frames = ['*', '+', '.', ' '];
                    let ch = frames[(e.ttl as usize / 2).min(3)];
                    (ch, 12)
                }
                EntityKind::FxScore(_) => ('+', 6),
            };
            if ex < COLS && ey >= PLAY_TOP && ey <= PLAY_BOTTOM {
                buf.set(ex, ey, Cell::new(ch, fg, 0));
            }
        }

        // boss
        if matches!(
            session.phase,
            PlayPhase::BossIntro | PlayPhase::BossFight | PlayPhase::BossDeath
        ) {
            if let Some(ref boss) = session.boss_cfg {
                let frame = session.boss_frame();
                let fg = match session.boss_anim {
                    crate::sim::BossAnim::Attack => boss.colors.attack,
                    crate::sim::BossAnim::Hit => 12,
                    _ => boss.colors.body,
                };
                let weak = Some((
                    boss.weak_point.x,
                    boss.weak_point.y,
                    boss.colors.weak,
                ));
                let ax = (session.boss_anchor_x + shake).max(0) as usize;
                let ay = session.boss_anchor_y as usize;
                buf.draw_art(ax as i32, ay as i32, frame, fg, 0, weak);
            }
        }

        // player
        let px = (session.player_x + shake).max(0) as usize;
        let invuln_flash = session.invuln > 0 && session.invuln % 4 < 2;
        if !invuln_flash {
            let fg = if session.shield > 0 { 3 } else { 2 };
            buf.set(px, PLAYER_ROW, Cell::new('^', fg, 0));
        }

        // HUD
        buf.draw_text(
            1,
            0,
            &format!(
                " SCORE:{:08} LV:{} LIVES:{} SH:{} BM:{} x{}",
                session.score,
                session.level,
                session.lives,
                session.shield,
                session.bombs,
                session.score_multiplier
            ),
            15,
            1,
        );
        buf.draw_text(
            1,
            1,
            &format!(
                " KILLS:{}/{}  {:8}  COMBO:{}",
                session.enemies_killed,
                session.level_cfg.wave_quota,
                session.level_cfg.name,
                session.combo
            ),
            7,
            0,
        );

        // status line
        let msg = match session.phase {
            PlayPhase::BossIntro => session.message.clone(),
            PlayPhase::BossFight => format!(
                "BOSS: {} HP:{}",
                session.boss_cfg.as_ref().map(|b| b.name.as_str()).unwrap_or(""),
                session.boss_hp.max(0)
            ),
            PlayPhase::LevelClear => ">>> WARP TO NEXT SECTOR <<<".into(),
            PlayPhase::BossDeath => "BOSS DESTROYED!".into(),
            _ => format!("SYSOP SECTOR // {}", session.level_cfg.name),
        };
        buf.draw_text(1, STATUS_TOP, &msg, 14, 0);
        if session.phase == PlayPhase::BossFight {
            let bar_w = 40usize;
            let hp_pct = if let Some(ref b) = session.boss_cfg {
                (session.boss_hp.max(0) as usize * bar_w) / b.hp as usize
            } else {
                0
            };
            let bar: String = (0..bar_w)
                .map(|i| if i < hp_pct { '=' } else { '-' })
                .collect();
            buf.draw_text(20, STATUS_TOP + 1, &bar, 12, 0);
        }

        buf
    }

    fn draw_game_over(&self) -> ScreenBuffer {
        let mut buf = ScreenBuffer::new();
        fill_hud_bar(&mut buf);
        buf.draw_text(28, 10, "GAME OVER", 12, 0);
        buf.draw_text(26, 12, &format!("SCORE: {:08}", self.final_score), 15, 0);
        buf.draw_text(22, 14, "PRESS ENTER", 7, 0);
        buf
    }

    fn draw_continue(&self) -> ScreenBuffer {
        let mut buf = self.draw_session(false);
        buf.draw_text(22, 10, "CONTINUE?", 14, 0);
        if let Some(ref s) = self.session {
            buf.draw_text(
                18,
                12,
                &format!("PRESS C  ({})  SCORE: {:08}", s.continues_left, s.score),
                15,
                0,
            );
        }
        buf.draw_text(20, 14, &format!("TIME: {:02}", self.continue_timer / 60), 6, 0);
        buf
    }

    fn draw_high_score_entry(&self) -> ScreenBuffer {
        let mut buf = ScreenBuffer::new();
        fill_hud_bar(&mut buf);
        buf.draw_text(22, 10, "NEW HIGH SCORE!", 14, 0);
        buf.draw_text(24, 12, &format!("{:08}", self.final_score), 15, 0);
        let mut init = self.initials.clone();
        while init.len() < 3 {
            init.push('_');
        }
        buf.draw_text(28, 14, &format!("{} _ _", init), 10, 0);
        buf.draw_text(18, 16, "ENTER 3 INITIALS (A-Z)", 7, 0);
        buf
    }

    fn draw_victory(&self) -> ScreenBuffer {
        let mut buf = ScreenBuffer::new();
        fill_hud_bar(&mut buf);
        buf.draw_text(24, 9, "VICTORY!", 10, 0);
        buf.draw_text(18, 11, "ALL SECTORS CLEARED", 14, 0);
        buf.draw_text(26, 13, &format!("{:08}", self.final_score), 15, 0);
        buf.draw_text(20, 15, "PRESS ENTER", 7, 0);
        buf
    }
}

pub fn run_game_loop(mut game: Game) -> std::io::Result<()> {
    let tick = Duration::from_micros(1_000_000 / crate::grid::TICK_RATE);
    let mut last = Instant::now();
    let mut acc = Duration::ZERO;
    let mut input = InputState::default();
    let mut renderer = crate::render::TerminalRenderer::new();
    let mut rng = rand::thread_rng();

    loop {
        poll_input(&mut input);
        if input.quit && matches!(game.state, GameState::Title) {
            break;
        }

        acc += last.elapsed();
        last = Instant::now();

        while acc >= tick {
            acc -= tick;
            let buffer = game.tick(&input, &mut rng);
            renderer.render(&buffer)?;
        }

        std::thread::sleep(Duration::from_millis(1));
    }
    Ok(())
}
