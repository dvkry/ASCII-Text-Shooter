mod audio;
mod content;
mod entities;
mod game;
mod grid;
mod input;
mod persist;
mod render;
mod sim;

use clap::Parser;
use game::{run_game_loop, Game};
use render::TerminalRenderer;
use std::process;

#[derive(Parser, Debug)]
#[command(name = "ascii-shooter", about = "Retro ASCII terminal space shooter")]
struct Args {
    #[arg(long, default_value_t = false)]
    mute: bool,

    #[arg(long, default_value_t = 1)]
    level: u32,
}

fn main() {
    let args = Args::parse();

    if let Err(e) = TerminalRenderer::setup_terminal() {
        eprintln!("Failed to init terminal: {e}");
        process::exit(1);
    }

    let audio = audio::spawn_audio(args.mute);
    let mut game = Game::new(audio, args.mute);

    let result = run_game_loop(game);

    let _ = TerminalRenderer::restore_terminal();

    if let Err(e) = result {
        eprintln!("Error: {e}");
        process::exit(1);
    }
}
