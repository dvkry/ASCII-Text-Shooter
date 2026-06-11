# ASCII Text Shooter — Design Index

Greenfield terminal shooter: Apple II / BBS aesthetic, 16 ANSI colors, 80×24 grid, 10 levels, ASCII bosses, chiptune audio.

## Documents

| Document | Purpose |
|----------|---------|
| [docs/technical-plan.md](docs/technical-plan.md) | Full technical implementation plan (25 sections) |
| [docs/content-authoring.md](docs/content-authoring.md) | How to add levels, bosses, enemies without code |
| [docs/collision-checklist.md](docs/collision-checklist.md) | Edge-case test matrix |
| [docs/content-schemas/level.schema.yaml](docs/content-schemas/level.schema.yaml) | Level YAML schema |
| [docs/content-schemas/boss.schema.yaml](docs/content-schemas/boss.schema.yaml) | Boss YAML schema |
| [docs/examples/level01.yaml](docs/examples/level01.yaml) | Example level 1 config |
| [docs/examples/bosses/sysop.yaml](docs/examples/bosses/sysop.yaml) | Example boss with frames |

## Locked constraints

- Native terminal app (Windows Terminal primary)
- Fixed 80×24 character grid; all movement/collision on grid
- 16 basic ANSI colors only; ASCII 32–126 for gameplay chars
- Single-char player ship; single-char enemies; multi-char bosses
- Main gun + bomb secondary; powerups (speed, shield, gun, bombs)
- 10 levels with boss at end; score, lives, continues, high scores
- Chiptune music + SFX with mute toggle

## Recommended stack

**Rust + crossterm + rodio** — see technical plan section 2 for rationale.

## Implementation order

1. MVP — player, grunts, collision, HUD (week 1)
2. Vertical slice — boss, powerups, audio (week 2)
3. Content — all 10 levels from YAML (week 3)
4. Polish — warp, shake, formations, attract mode (week 4)

## Status

**Playable Python build** — run `python -m ascii_shooter` or `run.bat`.

Rust sources in `src/` require MSVC or MinGW build tools on Windows (`cargo build --release`).
