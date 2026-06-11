# ASCII Text Shooter

Retro terminal space shooter — Apple II / BBS aesthetic, 80×24 grid, 16 ANSI colors, 10 levels with ASCII bosses.

## Quick start (Python)

```bat
pip install -r requirements.txt
run.bat
```

Or:

```bat
python -m ascii_shooter
```

### Controls

| Key | Action |
|-----|--------|
| Arrow keys / A D | Move |
| Space | Fire |
| B | Bomb |
| P / Esc | Pause |
| M | Mute |
| Q | Quit to title (during play) |
| Enter | Confirm |
| C | Continue (on game over) |

Run in **Windows Terminal** at 80×24 for best results.

## Rust build (optional)

The project includes a Rust implementation (`cargo build --release`). On Windows you need either:

- **Visual Studio Build Tools** with C++ workload, or
- **MinGW** (`dlltool.exe`) for the GNU toolchain

```bat
cargo run --release
```

## Content

Levels and bosses are data-driven YAML in [`content/`](content/).

Design docs: [`DESIGN.md`](DESIGN.md), [`docs/technical-plan.md`](docs/technical-plan.md).

## High scores

Stored at `%APPDATA%\ascii-shooter\scores.json`.
