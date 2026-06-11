pub const COLS: usize = 80;
pub const ROWS: usize = 24;
pub const HUD_TOP: usize = 2;
pub const PLAY_TOP: usize = 2;
pub const PLAY_BOTTOM: usize = 21;
pub const PLAY_HEIGHT: usize = PLAY_BOTTOM - PLAY_TOP + 1;
pub const PLAYER_ROW: usize = 21;
pub const STATUS_TOP: usize = 22;

pub const TICK_RATE: u64 = 60;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Cell {
    pub ch: char,
    pub fg: u8,
    pub bg: u8,
}

impl Cell {
    pub const EMPTY: Cell = Cell {
        ch: ' ',
        fg: 0,
        bg: 0,
    };

    pub fn new(ch: char, fg: u8, bg: u8) -> Self {
        Self { ch, fg, bg }
    }
}

#[derive(Clone)]
pub struct ScreenBuffer {
    pub cells: [[Cell; COLS]; ROWS],
}

impl ScreenBuffer {
    pub fn new() -> Self {
        Self {
            cells: [[Cell::EMPTY; COLS]; ROWS],
        }
    }

    pub fn clear_playfield(&mut self) {
        for y in PLAY_TOP..=PLAY_BOTTOM {
            for x in 0..COLS {
                self.cells[y][x] = Cell::EMPTY;
            }
        }
    }

    pub fn set(&mut self, x: usize, y: usize, cell: Cell) {
        if x < COLS && y < ROWS {
            self.cells[y][x] = cell;
        }
    }

    pub fn draw_text(&mut self, x: usize, y: usize, text: &str, fg: u8, bg: u8) {
        for (i, ch) in text.chars().enumerate() {
            let cx = x + i;
            if cx < COLS && y < ROWS {
                self.cells[y][cx] = Cell::new(ch, fg, bg);
            }
        }
    }

    pub fn draw_art(&mut self, anchor_x: i32, anchor_y: i32, rows: &[String], fg: u8, bg: u8, weak: Option<(usize, usize, u8)>) {
        for (dy, row) in rows.iter().enumerate() {
            for (dx, ch) in row.chars().enumerate() {
                if ch == ' ' {
                    continue;
                }
                let x = anchor_x + dx as i32;
                let y = anchor_y + dy as i32;
                if x < 0 || y < 0 {
                    continue;
                }
                let ux = x as usize;
                let uy = y as usize;
                let cell_fg = if let Some((wx, wy, wfg)) = weak {
                    if dx == wx && dy == wy {
                        wfg
                    } else {
                        fg
                    }
                } else {
                    fg
                };
                self.set(ux, uy, Cell::new(ch, cell_fg, bg));
            }
        }
    }
}

pub fn in_playfield(x: i32, y: i32) -> bool {
    x >= 0 && x < COLS as i32 && y >= PLAY_TOP as i32 && y <= PLAY_BOTTOM as i32
}

pub fn chebyshev_dist(x1: i32, y1: i32, x2: i32, y2: i32) -> i32 {
    (x1 - x2).abs().max((y1 - y2).abs())
}
