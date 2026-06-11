use serde::Deserialize;
use std::collections::HashMap;
use std::fs;
use std::path::PathBuf;

#[derive(Debug, Clone, Deserialize, serde::Serialize)]
pub struct EnemyWeights {
    pub grunt: u32,
    pub weaver: u32,
    pub gunner: u32,
    pub tank: u32,
    pub mine: u32,
}

#[derive(Debug, Clone, Deserialize, serde::Serialize)]
pub struct LevelConfig {
    pub id: u32,
    pub name: String,
    pub music_track: String,
    pub star_speed: [u32; 3],
    pub spawn_interval: u32,
    pub max_enemies: u32,
    pub wave_quota: u32,
    pub enemy_weights: EnemyWeights,
    #[serde(default)]
    pub obstacle_density: f32,
    #[serde(default = "default_drop")]
    pub powerup_drop_chance: f32,
    pub boss_id: String,
    pub perfect_clear_bonus: u32,
    #[serde(default = "default_speed")]
    pub speed_multiplier: f32,
}

fn default_drop() -> f32 {
    0.12
}
fn default_speed() -> f32 {
    1.0
}

#[derive(Debug, Clone, Deserialize, serde::Serialize)]
pub struct WeakPoint {
    pub x: usize,
    pub y: usize,
    pub char: String,
    #[serde(default = "default_mult")]
    pub damage_multiplier: f32,
}

fn default_mult() -> f32 {
    2.0
}

#[derive(Debug, Clone, Deserialize, serde::Serialize)]
pub struct BossColors {
    #[serde(default = "c_body")]
    pub body: u8,
    #[serde(default = "c_weak")]
    pub weak: u8,
    #[serde(default = "c_attack")]
    pub attack: u8,
}

fn c_body() -> u8 {
    9
}
fn c_weak() -> u8 {
    12
}
fn c_attack() -> u8 {
    13
}

#[derive(Debug, Clone, Deserialize, serde::Serialize)]
pub struct BossConfig {
    pub id: String,
    pub name: String,
    pub width: usize,
    pub height: usize,
    pub hp: i32,
    pub bonus_points: u32,
    #[serde(default)]
    pub intro_taunt: String,
    pub weak_point: WeakPoint,
    pub attacks: Vec<String>,
    #[serde(default = "default_attack_interval")]
    pub attack_interval_ticks: u32,
    #[serde(default = "default_move")]
    pub move_speed: i32,
    #[serde(default)]
    pub colors: BossColors,
    pub frames: BossFrames,
}

fn default_attack_interval() -> u32 {
    90
}
fn default_move() -> i32 {
    1
}

#[derive(Debug, Clone, Deserialize, serde::Serialize)]
pub struct BossFrames {
    pub idle: Vec<String>,
    #[serde(default)]
    pub attack: Vec<String>,
    #[serde(default)]
    pub hit: Vec<String>,
    #[serde(default)]
    pub death: Vec<String>,
}

pub struct ContentDb {
    pub levels: Vec<LevelConfig>,
    pub bosses: HashMap<String, BossConfig>,
}

impl ContentDb {
    pub fn load() -> Self {
        let base = content_dir();
        let mut levels = Vec::new();
        for i in 1..=10 {
            let path = base.join(format!("levels/level{:02}.yaml", i));
            if let Ok(data) = fs::read_to_string(&path) {
                if let Ok(level) = serde_yaml::from_str(&data) {
                    levels.push(level);
                }
            }
        }
        if levels.is_empty() {
            levels = builtin_levels();
        }

        let mut bosses = HashMap::new();
        let boss_names = [
            "sysop", "modem", "baud", "upload", "warez", "ansi", "rip", "phreak", "root",
            "sysadmin",
        ];
        for name in boss_names {
            let path = base.join(format!("bosses/{}.yaml", name));
            if let Ok(data) = fs::read_to_string(&path) {
                if let Ok(boss) = serde_yaml::from_str::<BossConfig>(&data) {
                    bosses.insert(name.to_string(), boss);
                }
            }
        }
        if bosses.is_empty() {
            bosses = builtin_bosses();
        }

        Self { levels, bosses }
    }

    pub fn level(&self, n: u32) -> Option<&LevelConfig> {
        self.levels.iter().find(|l| l.id == n)
    }

    pub fn boss(&self, id: &str) -> Option<&BossConfig> {
        self.bosses.get(id)
    }
}

fn content_dir() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("content")
}

fn builtin_levels() -> Vec<LevelConfig> {
    serde_yaml::from_str(include_str!("../content/levels/level01.yaml"))
        .ok()
        .into_iter()
        .chain(builtin_levels_rest())
        .collect()
}

fn builtin_levels_rest() -> impl Iterator<Item = LevelConfig> {
    let table: &[(u32, &str, u32, u32, u32, u32, u32, u32, u32, u32, u32, f32, &str, u32)] = &[
        (2, "MODEM", 42, 10, 30, 60, 25, 15, 0, 0, 0.03, "modem", 5500),
        (3, "BAUD", 40, 10, 35, 50, 25, 20, 5, 0, 0.04, "baud", 6000),
        (4, "UPLOAD", 38, 12, 40, 45, 25, 20, 10, 0, 0.05, "upload", 6500),
        (5, "WAREZ", 36, 12, 45, 40, 20, 25, 10, 5, 0.06, "warez", 7000),
        (6, "ANSI", 34, 14, 50, 35, 20, 25, 15, 5, 0.07, "ansi", 7500),
        (7, "RIP", 32, 16, 55, 30, 20, 25, 20, 5, 0.08, "rip", 8000),
        (8, "PHREAK", 30, 16, 60, 25, 15, 30, 20, 10, 0.09, "phreak", 8500),
        (9, "ROOT", 28, 18, 65, 20, 15, 30, 25, 10, 0.10, "root", 9000),
        (
            10, "SYSADMIN", 26, 20, 70, 15, 10, 30, 30, 15, 0.12, "sysadmin", 10000,
        ),
    ];
    table.iter().map(|r| {
        let star = match r.0 {
            2 => [1, 2, 4],
            3 => [2, 3, 4],
            4 => [2, 3, 5],
            5 => [2, 4, 5],
            6 => [3, 4, 6],
            7 => [3, 4, 6],
            8 => [3, 5, 7],
            9 => [4, 5, 7],
            _ => [4, 6, 8],
        };
        let music = match r.0 {
            1..=2 => "track_01",
            3..=4 => "track_02",
            5..=6 => "track_03",
            7..=8 => "track_04",
            _ => "track_05",
        };
        LevelConfig {
            id: r.0,
            name: r.1.to_string(),
            music_track: music.to_string(),
            star_speed: star,
            spawn_interval: r.2,
            max_enemies: r.3,
            wave_quota: r.4,
            enemy_weights: EnemyWeights {
                grunt: r.5,
                weaver: r.6,
                gunner: r.7,
                tank: r.8,
                mine: r.9,
            },
            obstacle_density: r.10,
            powerup_drop_chance: 0.12,
            boss_id: r.11.to_string(),
            perfect_clear_bonus: r.12,
            speed_multiplier: 1.0 + (r.0 as f32 - 1.0) * 0.05,
        }
    })
}

fn builtin_bosses() -> HashMap<String, BossConfig> {
    let mut m = HashMap::new();
    if let Ok(b) = serde_yaml::from_str::<BossConfig>(include_str!("../content/bosses/sysop.yaml")) {
        m.insert("sysop".into(), b);
    }
    if let Ok(b) = serde_yaml::from_str::<BossConfig>(include_str!("../content/bosses/warez.yaml")) {
        m.insert("warez".into(), b);
    }
    if let Ok(b) =
        serde_yaml::from_str::<BossConfig>(include_str!("../content/bosses/sysadmin.yaml"))
    {
        m.insert("sysadmin".into(), b);
    }
    for (id, name, hp, bonus, taunt, attacks) in [
        (
            "modem",
            "Modem King",
            60,
            3500,
            "DIALING...",
            vec!["aimed"],
        ),
        (
            "baud",
            "Baud Beast",
            70,
            4000,
            "2400 BAUD ONLY",
            vec!["spray", "spawn"],
        ),
        (
            "upload",
            "Upload U.F.O.",
            85,
            4500,
            "UPLOADING VIRUS",
            vec!["sweep"],
        ),
        (
            "ansi",
            "ANSI Artillery",
            115,
            5500,
            "ART ATTACK!",
            vec!["spray", "aimed"],
        ),
        (
            "rip",
            "RIP Router",
            130,
            6000,
            "PACKET LOSS",
            vec!["sweep", "spawn"],
        ),
        (
            "phreak",
            "Phreak Phantom",
            150,
            6500,
            "PHREAK OUT",
            vec!["spray", "aimed", "spawn"],
        ),
        (
            "root",
            "Root Access",
            175,
            7500,
            "SUDO DESTROY",
            vec!["spray", "aimed", "spawn"],
        ),
    ] {
        m.insert(
            id.to_string(),
            generic_boss(id, name, hp, bonus, taunt, attacks),
        );
    }
    m
}

fn generic_boss(
    id: &str,
    name: &str,
    hp: i32,
    bonus: u32,
    taunt: &str,
    attacks: Vec<&str>,
) -> BossConfig {
    BossConfig {
        id: id.to_string(),
        name: name.to_string(),
        width: 15,
        height: 5,
        hp,
        bonus_points: bonus,
        intro_taunt: taunt.to_string(),
        weak_point: WeakPoint {
            x: 7,
            y: 1,
            char: "O".into(),
            damage_multiplier: 2.0,
        },
        attacks: attacks.into_iter().map(String::from).collect(),
        attack_interval_ticks: 90,
        move_speed: 1,
        colors: BossColors {
            body: 9,
            weak: 12,
            attack: 13,
        },
        frames: BossFrames {
            idle: vec![
                "   /=====\\   ".into(),
                "  |  O O  |  ".into(),
                "  |   ^   |  ".into(),
                "   \\___/   ".into(),
                "             ".into(),
            ],
            attack: vec![
                "   /=====\\   ".into(),
                "  |  > <  |  ".into(),
                "  |   ^   |  ".into(),
                "   \\===O/   ".into(),
                "      |      ".into(),
            ],
            hit: vec![
                "   /=====\\   ".into(),
                "  |  X X  |  ".into(),
                "  |   ^   |  ".into(),
                "   \\___/   ".into(),
                "             ".into(),
            ],
            death: vec![
                "   /=====\\   ".into(),
                "  |  * *  |  ".into(),
                "  |   *   |  ".into(),
                "   \\*** /   ".into(),
                "    *****    ".into(),
            ],
        },
    }
}
