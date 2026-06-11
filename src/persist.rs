use serde::{Deserialize, Serialize};
use std::fs;
use std::path::PathBuf;

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct HighScoreEntry {
    pub initials: String,
    pub score: u32,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct ScoreStore {
    pub entries: Vec<HighScoreEntry>,
}

impl ScoreStore {
    pub fn load() -> Self {
        let path = scores_path();
        if let Ok(data) = fs::read_to_string(&path) {
            serde_json::from_str(&data).unwrap_or_default()
        } else {
            ScoreStore::default()
        }
    }

    pub fn save(&self) {
        let path = scores_path();
        if let Some(parent) = path.parent() {
            let _ = fs::create_dir_all(parent);
        }
        if let Ok(json) = serde_json::to_string_pretty(self) {
            let _ = fs::write(path, json);
        }
    }

    pub fn qualifies(&self, score: u32) -> bool {
        self.entries.len() < 10 || score > self.entries.last().map(|e| e.score).unwrap_or(0)
    }

    pub fn insert(&mut self, entry: HighScoreEntry) {
        self.entries.push(entry);
        self.entries.sort_by(|a, b| b.score.cmp(&a.score));
        self.entries.truncate(10);
    }

    pub fn top(&self) -> Option<&HighScoreEntry> {
        self.entries.first()
    }
}

fn scores_path() -> PathBuf {
    if let Ok(app) = std::env::var("APPDATA") {
        PathBuf::from(app).join("ascii-shooter").join("scores.json")
    } else {
        PathBuf::from("scores.json")
    }
}
