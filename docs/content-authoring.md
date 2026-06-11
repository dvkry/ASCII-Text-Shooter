# Content Authoring Guide

How to add levels, bosses, enemies, and FX without modifying the game engine.

## Quick start

1. Copy [examples/level01.yaml](examples/level01.yaml) to `content/levels/levelNN.yaml`.
2. Copy [examples/bosses/sysop.yaml](examples/bosses/sysop.yaml) to `content/bosses/{id}.yaml`.
3. Run `cargo run -- validate-content` (once implemented).
4. Play-test in Windows Terminal at 80×24.

## Level files

**Path:** `content/levels/level01.yaml` … `level10.yaml`

| Field | Tips |
|-------|------|
| `spawn_interval` | Lower = harder. Level 1 = 45 ticks (~0.75 s). Level 10 ≈ 26. |
| `wave_quota` | Total kills before boss. Should take 2–4 minutes per level. |
| `enemy_weights` | Introduce `tank` from level 3, `mine` from level 5. |
| `obstacle_density` | Keep ≤ 0.12 until level 10 to avoid unfair spawns. |
| `boss_id` | Must match a file in `content/bosses/` (no extension). |

## Boss files

**Path:** `content/bosses/{id}.yaml`

### Art rules

1. Every row in every frame must have **exactly** `width` characters (pad with spaces).
2. Use only ASCII 32–126. Backslash in YAML strings: `\\` for one `\`.
3. Space = transparent (no collision, no draw).
4. Boss must fit in playfield: `width ≤ 40`, `anchor_y + height ≤ 22`.
5. Center boss horizontally: `anchor_x = (80 - width) / 2`.

### Animation states

| State | When played |
|-------|-------------|
| `idle` | Default loop, 30 ticks per frame |
| `attack` | During attack pattern, 15 ticks |
| `hit` | On damage, 8 ticks one-shot |
| `death` | On HP=0, 60 ticks then level clear |

Minimum viable boss: `idle` + `death` only.

### Weak point

- Pick one visible char (usually `O`, `^`, or `*`).
- Coordinates relative to top-left of art (0,0).
- Must match the char at that position in all frames where it appears.

## Enemy definitions

**Path:** `content/enemies.yaml` (shared)

```yaml
grunt:
  char: V
  hp: 1
  vy: 1
  ai: straight
  score: 100
  color: 4

weaver:
  char: W
  hp: 1
  vy: 1
  ai: weave
  vx_amplitude: 2
  score: 150
  color: 4
```

New AI types require an engine change; reuse existing: `straight`, `weave`, `shooter`, `armored`, `mine`.

## Powerups

| Letter | Effect | Color |
|--------|--------|-------|
| G | Gun upgrade (+1 tier, max 3) | magenta |
| H | Shield +3 hits | magenta |
| S | Speed +1 (max +4) | magenta |
| B | Bombs +2 (max 9) | magenta |
| P | Bonus 500 points | magenta |

Drop table is global; level only sets `powerup_drop_chance`.

## FX templates

**Path:** `content/fx.yaml`

Reference by name in enemy `death_fx: small_explosion` or bomb `fx: bomb_ring`.

## Title / boot art

**Path:** `assets/title/logo.ascii`

Plain text file, 80 cols max per line. Used by boot and title states only.

## Validation errors (common)

| Error | Fix |
|-------|-----|
| Row width mismatch | Pad row to exact `width` chars |
| Unknown boss_id | Create boss YAML or fix typo |
| Weights all zero | At least one enemy weight > 0 |
| Boss too tall | Reduce rows or split across intro pan |

## Testing new content

1. `cargo run -- --level 3` (debug flag, once implemented)
2. Enable god mode in dev builds only for boss iteration.
3. Screenshot boss intro at row 22 for alignment check.
