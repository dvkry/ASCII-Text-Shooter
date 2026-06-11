use crate::grid::{Cell, ScreenBuffer, COLS, ROWS};
use crossterm::{
    cursor::Show,
    execute,
    terminal::{disable_raw_mode, enable_raw_mode, EnterAlternateScreen, LeaveAlternateScreen},
};
use std::io::{self, stdout, Write};

pub struct TerminalRenderer {
    pub previous: ScreenBuffer,
    pub first_frame: bool,
}

impl TerminalRenderer {
    pub fn new() -> Self {
        Self {
            previous: ScreenBuffer::new(),
            first_frame: true,
        }
    }

    pub fn setup_terminal() -> io::Result<()> {
        enable_raw_mode()?;
        execute!(stdout(), EnterAlternateScreen, crossterm::cursor::Hide)?;
        Ok(())
    }

    pub fn restore_terminal() -> io::Result<()> {
        execute!(stdout(), Show, LeaveAlternateScreen)?;
        disable_raw_mode()?;
        Ok(())
    }

    pub fn render(&mut self, buffer: &ScreenBuffer) -> io::Result<()> {
        let mut out = stdout();
        if self.first_frame {
            write!(out, "\x1b[?25l\x1b[2J")?;
            self.first_frame = false;
        }

        let mut changes = 0usize;
        let mut batch = String::with_capacity(8192);
        let mut last_fg = 255u8;
        let mut last_bg = 255u8;

        for y in 0..ROWS {
            for x in 0..COLS {
                let cell = buffer.cells[y][x];
                let prev = self.previous.cells[y][x];
                if cell == prev {
                    continue;
                }
                changes += 1;
                if changes > 2000 {
                    break;
                }
                batch.push_str(&format!("\x1b[{};{}H", y + 1, x + 1));
                if cell.fg != last_fg {
                    batch.push_str(&format!("\x1b[{}m", 30 + cell.fg));
                    last_fg = cell.fg;
                }
                if cell.bg != last_bg {
                    batch.push_str(&format!("\x1b[{}m", 40 + cell.bg));
                    last_bg = cell.bg;
                }
                batch.push(cell.ch);
                self.previous.cells[y][x] = cell;
            }
        }

        out.write_all(batch.as_bytes())?;
        out.flush()?;
        Ok(())
    }

    pub fn force_full(&mut self, buffer: &ScreenBuffer) -> io::Result<()> {
        self.previous = ScreenBuffer::new();
        self.first_frame = true;
        self.render(buffer)
    }
}

pub fn fill_hud_bar(buffer: &mut ScreenBuffer) {
    for x in 0..COLS {
        buffer.cells[0][x] = Cell::new(' ', 15, 1);
        buffer.cells[1][x] = Cell::new('-', 7, 0);
    }
}
