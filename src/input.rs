use crossterm::event::{self, Event, KeyCode, KeyEvent, KeyModifiers};
use std::time::Duration;

#[derive(Clone, Copy, Default, Debug)]
pub struct InputState {
    pub left: bool,
    pub right: bool,
    pub fire: bool,
    pub bomb: bool,
    pub pause: bool,
    pub mute: bool,
    pub confirm: bool,
    pub quit: bool,
    pub char_input: Option<char>,
}

impl InputState {
    pub fn clear_frame(&mut self) {
        self.bomb = false;
        self.pause = false;
        self.mute = false;
        self.confirm = false;
        self.quit = false;
        self.char_input = None;
    }
}

pub fn poll_input(state: &mut InputState) {
    state.clear_frame();
    while event::poll(Duration::ZERO).unwrap_or(false) {
        if let Ok(Event::Key(KeyEvent { code, modifiers, .. })) = event::read() {
            match code {
                KeyCode::Left | KeyCode::Char('a') | KeyCode::Char('A') => state.left = true,
                KeyCode::Right | KeyCode::Char('d') | KeyCode::Char('D') => state.right = true,
                KeyCode::Char(' ') => state.fire = true,
                KeyCode::Char('b') | KeyCode::Char('B') => state.bomb = true,
                KeyCode::Char('p') | KeyCode::Char('P') | KeyCode::Esc => state.pause = true,
                KeyCode::Char('m') | KeyCode::Char('M') => state.mute = true,
                KeyCode::Enter => state.confirm = true,
                KeyCode::Char('q') | KeyCode::Char('Q') => state.quit = true,
                KeyCode::Char('c') | KeyCode::Char('C') => state.char_input = Some('C'),
                KeyCode::Char(c) if !modifiers.contains(KeyModifiers::CONTROL) => {
                    if c.is_ascii_alphabetic() {
                        state.char_input = Some(c.to_ascii_uppercase());
                    }
                }
                _ => {}
            }
        }
    }
}
