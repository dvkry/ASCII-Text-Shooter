use rand::Rng;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum EnemyKind {
    Grunt,
    Weaver,
    Gunner,
    Tank,
    Mine,
}

impl EnemyKind {
    pub fn char(self) -> char {
        match self {
            EnemyKind::Grunt => 'V',
            EnemyKind::Weaver => 'W',
            EnemyKind::Gunner => 'M',
            EnemyKind::Tank => 'K',
            EnemyKind::Mine => '@',
        }
    }

    pub fn hp(self) -> i32 {
        match self {
            EnemyKind::Tank => 2,
            _ => 1,
        }
    }

    pub fn score(self) -> u32 {
        match self {
            EnemyKind::Grunt => 100,
            EnemyKind::Weaver => 150,
            EnemyKind::Gunner => 200,
            EnemyKind::Tank => 300,
            EnemyKind::Mine => 250,
        }
    }

    pub fn color(self) -> u8 {
        4
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum PowerupKind {
    Gun,
    Shield,
    Speed,
    Bomb,
    Points,
}

impl PowerupKind {
    pub fn letter(self) -> char {
        match self {
            PowerupKind::Gun => 'G',
            PowerupKind::Shield => 'H',
            PowerupKind::Speed => 'S',
            PowerupKind::Bomb => 'B',
            PowerupKind::Points => 'P',
        }
    }

    pub fn random(rng: &mut impl Rng) -> Self {
        match rng.gen_range(0..5) {
            0 => PowerupKind::Gun,
            1 => PowerupKind::Shield,
            2 => PowerupKind::Speed,
            3 => PowerupKind::Bomb,
            _ => PowerupKind::Points,
        }
    }
}

#[derive(Clone, Copy, Debug)]
pub enum EntityKind {
    Enemy(EnemyKind),
    PlayerBullet,
    EnemyBullet,
    Powerup(PowerupKind),
    Obstacle,
    FxExplosion,
    FxScore(u32),
}

#[derive(Clone, Debug)]
pub struct Entity {
    pub id: u32,
    pub kind: EntityKind,
    pub x: i32,
    pub y: i32,
    pub hp: i32,
    pub vx: i32,
    pub vy: i32,
    pub ttl: u32,
    pub phase: u32,
    pub data: i32,
}

#[derive(Clone, Debug)]
pub struct Star {
    pub x: usize,
    pub y: usize,
    pub layer: u8,
    pub ch: char,
    pub fg: u8,
}

pub struct Starfield {
    pub stars: Vec<Star>,
    pub scroll_acc: [u32; 3],
}

impl Starfield {
    pub fn new(speeds: [u32; 3]) -> Self {
        let mut rng = rand::thread_rng();
        let mut stars = Vec::with_capacity(120);
        for layer in 0..3u8 {
            let (ch, fg) = match layer {
                0 => ('.', 1),
                1 => (':', 3),
                _ => ('*', 6),
            };
            let count = 30 + layer * 10;
            for _ in 0..count {
                stars.push(Star {
                    x: rng.gen_range(0..80),
                    y: rng.gen_range(2..22),
                    layer,
                    ch,
                    fg,
                });
            }
        }
        let _ = speeds;
        Self {
            stars,
            scroll_acc: [0; 3],
        }
    }

    pub fn tick(&mut self, speeds: [u32; 3]) {
        for layer in 0..3 {
            self.scroll_acc[layer] += speeds[layer as usize];
            while self.scroll_acc[layer] >= 60 {
                self.scroll_acc[layer] -= 60;
                for star in &mut self.stars {
                    if star.layer == layer as u8 {
                        star.y += 1;
                        if star.y > 21 {
                            star.y = 2;
                            star.x = rand::thread_rng().gen_range(0..80);
                        }
                    }
                }
            }
        }
    }
}
