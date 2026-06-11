# ASCII Text Shooter — Technical Implementation Plan

**Version:** 1.0  
**Status:** Design specification (no implementation code)  
**Target:** Native terminal app on Windows 10/11 (Windows Terminal primary)

---

## 1. Executive Summary

ASCII Text Shooter is a vertically scrolling arcade shooter rendered entirely on a fixed 80×24 monospace character grid using 16 ANSI colors. The player controls a single-character ship at the bottom of a playfield, destroys falling single-character enemies, collects letter-coded powerups, and confronts multi-character ASCII bosses at the end of each of 10 progressively harder levels. The engine uses a fixed 60 Hz simulation tick decoupled from terminal rendering via double-buffered diff output to minimize flicker. Audio runs on a separate thread using procedural chiptune synthesis and a queued SFX mixer. Content (levels, waves, bosses, animations) is data-driven via YAML/JSON files so new enemies and bosses can be added without engine changes. Recommended stack: **Rust + crossterm + rodio**, chosen for performance, cross-terminal ANSI control, and reliable Windows audio threading.

---

## 2. Tech Stack Recommendation

### Primary stack (recommended)

| Layer | Choice | Rationale |
|-------|--------|-----------|
| Language | **Rust** | Predictable performance, no GC pauses during 60 Hz tick, strong typing for grid/collision logic, single binary distribution |
| Terminal I/O | **crossterm 0.27+** | Cross-platform raw mode, non-blocking input, cursor hide/show, ANSI color, Windows Terminal tested |
| Audio | **rodio** + custom chiptune synth | Separate audio thread, low latency SFX queue, WAV/PCM generation for music loops |
| Serialization | **serde** + **serde_yaml** | Human-editable level/boss content files |
| CLI | **clap** | `--mute`, `--difficulty`, `--demo` flags |
| Testing | **cargo test** | Unit tests for collision, spawner, scoring |

### Alternatives rejected

| Alternative | Why rejected |
|-------------|--------------|
| Python + blessed/rich | GIL contention with audio thread; higher input/render latency at 60 Hz |
| Node + blessed | Heavier runtime; weaker terminal raw-mode story on Windows |
| Go + tcell | Viable but weaker ecosystem for chiptune; less common for game sim loops |
| External tracker files (.mod/.xm) | Adds asset pipeline complexity; procedural chiptune fits solo scope |
| Unicode box-drawing everywhere | Plan locks ASCII 32–126 for compatibility; HUD uses `+`, `-`, `|` only |

---

## 3. Terminal Compatibility Matrix

| Environment | Support | Notes |
|-------------|---------|-------|
| Windows Terminal | **Primary** | Full 16-color ANSI, smooth rendering, recommended font: Cascadia Mono 16px |
| PowerShell 7+ | Supported | Launch via `ascii-shooter.exe`; ensure `$Host.UI.RawUI` not used (crossterm handles I/O) |
| cmd.exe | Supported | Functional; slightly slower paste/resize behavior |
| Windows Console (legacy) | Best-effort | ANSI may need `ENABLE_VIRTUAL_TERMINAL_PROCESSING`; document in README |
| Linux/macOS | Secondary | crossterm works; test on iTerm2, Alacritty; no official QA in v1 |

### Flicker mitigation strategy

1. **Alternate screen buffer** — `ESC[?1049h` on enter, restore on exit.
2. **Hide cursor** — `ESC[?25l` during gameplay.
3. **Double buffer** — Maintain `ScreenBuffer[24][80]` of `{ch, fg, bg}` per cell.
4. **Diff-only render** — Each frame, emit ANSI only for changed cells (cap 400 writes/frame budget).
5. **No full clear per frame** — Avoid `ESC[2J`; overwrite changed cells in place.
6. **Fixed grid** — Refuse resize mid-game; detect `cols != 80 || rows != 24`, show message, pause.
7. **Batch writes** — Build one UTF-8 string per frame, single `stdout.write_all`.

---

## 4. Grid and Coordinate System

### Resolution

- **Terminal grid:** 80 columns × 24 rows (classic Apple II / DOS feel).
- **Origin:** Top-left `(0, 0)`; X increases right, Y increases down.

### Reserved regions

| Region | Rows | Cols | Purpose |
|--------|------|------|---------|
| HUD top | 0–1 | 0–79 | Score, level, lives, shield, bombs, combo |
| Playfield | 2–21 | 0–79 | Stars, entities, bullets, FX, boss |
| Status bottom | 22–23 | 0–79 | Messages, boss health bar, prompts |

- **Playfield size:** 80 × 20 cells.
- **Player row:** Fixed at row 21 (Y=21); X slides 1–78 (margin from walls).

### Render layers (back to front)

1. `Stars` — parallax background (`.`, `:`, `*`)
2. `Obstacles` — asteroids `#`, `%`
3. `Enemies` — hostile chars
4. `EnemyBullets`
5. `Powerups` — falling letters
6. `PlayerBullets`
7. `Player` — ship char `^` or `A`
8. `Boss` — multi-cell composite
9. `FX` — explosions, score popups, hit flashes

Layers are composited into the playfield buffer each tick before diff render.

---

## 5. 16-Color Palette Table

ANSI indices 0–15 (standard VGA). Background default: **index 0 (black)** except HUD row 0 uses **index 1 (blue)** for Apple II status-bar feel.

| Index | Name | Role | Example chars |
|-------|------|------|---------------|
| 0 | Black | Background, empty space | space |
| 1 | Blue | HUD bar background, star layer 1 | `.` |
| 2 | Green | Player ship, player bullets | `^`, `!` |
| 3 | Cyan | Star layer 2, shield indicator | `:`, `[S]` |
| 4 | Red | Enemy bullets, danger, low lives | `o`, `*` |
| 5 | Magenta | Powerups, combo text | `G`, `H`, `S`, `B`, `P` |
| 6 | Brown/Yellow | Star layer 3, score popups | `*`, `+100` |
| 7 | Light gray | UI borders, neutral text | `-`, `|` |
| 8 | Dark gray | Obstacles, mine fuse | `#`, `@` |
| 9 | Bright blue | Boss body (idle) | `#`, `\` |
| 10 | Bright green | Level clear, bonus text | `LEVEL CLEAR` |
| 11 | Bright cyan | Warp/streak FX | `\`, `/` |
| 12 | Bright red | Boss weak point, explosions | `*`, `X` |
| 13 | Bright magenta | Boss attack phase | `O`, `>` |
| 14 | Bright yellow | Player bomb, warnings | `O` (bomb), `!!!` |
| 15 | White | Title text, high score entry | ship name, HUD labels |

**Rule:** No RGB/truecolor escapes. All color via `ESC[3{n}m` / `ESC[4{n}m`.

---

## 6. Core Architecture Diagram

```mermaid
flowchart TB
    subgraph main [MainThread]
        Loop[GameLoop60Hz]
        Input[InputPoll]
        Sim[Simulation]
        Compose[LayerCompositor]
        Diff[DiffRenderer]
        Loop --> Input --> Sim --> Compose --> Diff
    end
    subgraph states [StateMachine]
        Boot --> Title --> Play --> BossFight --> LevelClear
        LevelClear --> Play
        Play --> GameOver
        GameOver --> HighScore --> Title
    end
    Sim --> states
    subgraph audioThread [AudioThread]
        Music[ChiptunePlayer]
        SFX[SFXQueue]
    end
    Sim -->|events| SFX
    states -->|track change| Music
    Diff -->|stdout ANSI| Terminal[WindowsTerminal]
```

### Module boundaries

| Module | Responsibility |
|--------|----------------|
| `main.rs` | CLI, init terminal, spawn audio thread, run loop |
| `game_loop.rs` | Fixed timestep accumulator, state dispatch |
| `state/*.rs` | Boot, Title, Play, Boss, LevelClear, GameOver, HighScore |
| `world/grid.rs` | Coordinate types, bounds checks |
| `world/entities.rs` | Entity lists, spawn/despawn |
| `world/collision.rs` | Grid collision resolution |
| `world/spawner.rs` | Wave timing, enemy weights |
| `world/boss.rs` | Boss FSM, hitboxes, attacks |
| `render/buffer.rs` | ScreenBuffer, cell type |
| `render/composite.rs` | Layer merge |
| `render/ansi.rs` | Diff output, color codes |
| `render/hud.rs` | HUD row strings |
| `input.rs` | Key map, edge vs level detection |
| `audio/mod.rs` | Thread bridge, mute flag |
| `audio/chiptune.rs` | Procedural music |
| `audio/sfx.rs` | One-shot sounds |
| `content/loader.rs` | Load YAML levels, bosses, enemies |
| `persist/scores.rs` | High score file I/O |

---

## 7. Entity Component Design

### Entity types

```text
EntityKind:
  Player
  Enemy(EnemyType)
  PlayerBullet
  EnemyBullet
  Powerup(PowerupKind)
  Obstacle
  BossSegment(BossId, cell_index)
  Fx(FxKind)
  Star(layer: u8)
```

### Common fields

| Field | Type | Notes |
|-------|------|-------|
| `id` | u32 | Unique per session |
| `x, y` | u8 | Grid position (top-left for multi-cell) |
| `vx, vy` | i8 | Cells per tick (sub-cell not used) |
| `hp` | u8 | Enemies/boss segments |
| `ttl` | u16 | Frames until despawn (bullets, FX) |
| `flags` | bitset | invuln, flashing, dying |

### Update order (each tick)

1. Read input → update player intent (move, fire, bomb).
2. Update stars (scroll).
3. Update spawner → maybe spawn enemy/powerup/obstacle.
4. Update enemies (AI, movement).
5. Update bullets (move, despawn if OOB).
6. Update powerups (drift down).
7. Update boss (if active).
8. **Collision pass** (see section 8).
9. Update FX (animate, expire).
10. Update combo timer, score popups.
11. Check win/lose conditions (level quota, boss dead, lives).

### Spawn/despawn rules

- Max entities: **64** active (hard cap).
- Max on-screen enemies: level-config `max_enemies` (8–24).
- Bullets despawn at playfield boundary (rows 2–21, cols 0–79).
- FX never block collision; purely visual layer.

---

## 8. Collision and Damage Model

### Algorithm

Use **entity list + cell occupancy map** (80×20 playfield):

1. Clear occupancy grid each tick.
2. Register boss segments, obstacles, enemies, powerups (blocking layers).
3. Move bullets; on entry to cell, query occupants.
4. Resolve in priority order: player bullets → enemies/boss; enemy bullets → player; player → powerups; enemies → player.

### Collision matrix

| A | B | Result |
|---|---|--------|
| PlayerBullet | Enemy | Enemy HP−1; bullet destroyed; hit FX |
| PlayerBullet | BossSegment | Segment HP−1 if not invuln frame; bullet destroyed |
| PlayerBullet | Obstacle | Both destroyed |
| EnemyBullet | Player | Shield−1 or life−1; bullet destroyed |
| Player | Enemy | Both destroyed; life−1 unless shield |
| Player | Powerup | Collect; apply effect |
| Player | Obstacle | Obstacle destroyed; life−1 or shield |
| Bomb | Any hostile in radius | Destroy; big FX |
| EnemyBullet | Shield active | Bullet destroyed; no damage |

### Shield behavior

- Absorbs **3 hits** (configurable per pickup).
- Visual: cyan `[S]` in HUD; ship flickers cyan every 4 frames when active.
- Bomb does not consume shield.

### Bomb behavior

- **Radius:** 5 cells (Manhattan) or 3×3 block (Chebyshev)—use **Chebyshev r=2** (5×5 area centered on player).
- **Ammo:** Start 3; max 9; `B` powerup adds 2.
- **Cooldown:** 90 ticks (1.5 s) after use.
- **Char:** `O` expanding ring FX for 12 frames; screen shake 6 frames.
- Damages boss weak point if in radius.

### Friendly fire

None. Player bullets ignore player. Enemy bullets ignore enemies.

---

## 9. Weapon Systems

### Main gun

| Tier | Fire rate (ticks) | Bullet char | Bullet vy | Unlock |
|------|-------------------|-------------|-----------|--------|
| 0 Default | 8 (7.5/s) | `!` | -2 | Start |
| 1 Wide | 8 | `!` × 3 spread | -2 | `G` powerup |
| 2 Rapid | 5 (12/s) | `!` | -2 | 2nd `G` |
| 3 Plasma | 5 | `\|` | -3 | 3rd `G` (max) |

- **Spread (tier 1+):** Center + optional side bullets at X−1, X+1 if clear.
- **Fire hold:** Auto-fire while Space held; respect cooldown ticks.

### Bomb / grenade

- Key: **B**
- Consumes 1 bomb stock; triggers area clear + FX.
- Does not fire if cooldown active or bombs=0.
- Score: 50% normal enemy points for bomb kills (anti-spam).

### Upgrade decay

- Weapon tier resets on death (continue keeps tier—design choice: **reset on death, keep on level clear**).
- Speed upgrades stack up to +4 (move every 2 ticks → every 1 tick).

---

## 10. Enemy and Wave System

### Spawner logic

Each level defines:

- `wave_quota` — enemies to kill before boss triggers.
- `spawn_interval_ticks` — base time between spawns.
- `enemy_weights` — weighted random table.
- `formation_script` — optional (phase 2) list of timed spawn patterns.

**Boss trigger:** When `enemies_killed >= wave_quota` AND no enemies/boss bullets remain → transition to `BossIntro`.

### Per-level config schema (YAML)

See [content-schemas/level.schema.yaml](content-schemas/level.schema.yaml) and [examples/level01.yaml](examples/level01.yaml).

```yaml
id: 1
name: SYSOP
music_track: track_01
star_speed: [1, 2, 3]          # 3 parallax layers, cells per 60 ticks
spawn_interval: 45             # ticks (~0.75s)
max_enemies: 8
wave_quota: 25
enemy_weights:
  grunt: 70
  weaver: 20
  gunner: 10
  tank: 0
  mine: 0
obstacle_density: 0.05         # per-spawn chance
powerup_drop_chance: 0.12
boss_id: boss_sysop
perfect_clear_bonus: 5000
```

### Enemy type definitions

| Type | Char | HP | Speed (vy) | Behavior |
|------|------|-----|------------|----------|
| grunt | V | 1 | 1 | Straight down |
| weaver | W | 1 | 1 | vy + sin wave vx |
| gunner | M | 1 | 1 | Fires every 90 ticks |
| tank | K | 2 | 1 | Straight; flash white on hit |
| mine | @ | 1 | 2 | Fuse 120 ticks then explodes (radius 2) |

---

## 11. Boss System

### ASCII frame format

Boss art stored as **rectangular string arrays** per animation frame in YAML:

```yaml
frames:
  idle:
    - "   /=====\\   "
    - "  |  O O  |  "
    - "  |   ^   |  "
    - "   \\___/   "
  hit:
    - "   /=====\\   "
    - "  |  X X  |  "
    ...
weak_point: { x: 6, y: 1, char: "O" }  # relative to boss origin
```

- Boss anchored at `(anchor_x, anchor_y)` top-left of art bounding box.
- Only non-space chars occupy cells.
- **Weak point:** Takes 2× damage; marked bright red when exposed.

### Boss FSM

```text
Hidden → IntroPan (slide in 40 ticks) → Idle → Attack (pattern) → HitStun (8 ticks) → Idle
       → Death (animation 60 ticks) → Defeated
```

### Hitboxes

- Each non-space char in frame = 1 HP segment (shared boss HP pool OR per-segment—use **shared pool** with visual segment flash).
- Boss total HP defined per boss (50–200 by level).

### Attack patterns (rotate per boss)

| Pattern | Description |
|---------|-------------|
| spray | 3 enemy bullets spread downward |
| aimed | Bullet toward player X |
| spawn | Summon 2 grunts at boss flanks |
| sweep | Boss moves X±20 over 60 ticks |

---

## 12. FX and Animation Pipeline

### FX kinds

| FxKind | Frames | Duration | Chars |
|--------|--------|----------|-------|
| SmallExplosion | 4 | 8 ticks | `*`, `+`, `.`, space |
| LargeExplosion | 6 | 12 ticks | `#`, `*`, `X`, `@` |
| HitFlash | 2 | 4 ticks | invert fg/bg on entity cell |
| ScorePopup | 1 | 30 ticks | `+500` drifts up 1 row every 10 ticks |
| BombRing | 3 | 12 ticks | expanding `O` ring |
| ColorCycle | 4 | 8 ticks | cycle fg index 12→14→6→15 |

### Definition format

```yaml
small_explosion:
  frames:
    - ["*", "*", "*"]
    - [".", "+", "."]
  tick_per_frame: 2
  layer: fx
```

### Grid alignment

- All FX templates are odd-width centered on impact cell.
- Score popups render at impact `(x, y-1)`; do not collide.

---

## 13. Rendering Pipeline

### Pipeline steps (each frame)

1. Simulate tick (may run 0–2 ticks if catching up).
2. Clear playfield layer in buffer (rows 2–21).
3. Composite layers → `ScreenBuffer`.
4. Draw HUD rows 0–1, 22–23 from templates.
5. Compare to `PreviousBuffer`; build diff list.
6. Emit ANSI: move cursor + set color + write char for each diff cell.
7. Swap buffers.

### Performance budget

| Metric | Budget |
|--------|--------|
| Logic tick | ≤ 2 ms |
| Composite | ≤ 1 ms |
| Diff + write | ≤ 8 ms (target 120 FPS render, 60 Hz sim) |
| Max diff cells/frame | 400 |
| Max entities | 64 |
| Max enemy bullets | 32 |

---

## 14. Input Handling

### Key map

| Key | Action |
|-----|--------|
| Left / A | Move left |
| Right / D | Move right |
| Space | Fire (hold auto) |
| B | Bomb |
| P | Pause toggle |
| M | Mute toggle |
| Q | Quit to title (confirm) |
| Esc | Pause |
| Enter | Confirm (title, game over, high score) |

### Movement

- Default: 1 cell every **3 ticks** (20 cells/s).
- Speed powerup: −1 tick per stack, min **1 tick** interval.

### Input poll

- Non-blocking each loop iteration via `crossterm::event::poll(Duration::ZERO)`.
- Edge-trigger bomb and pause; level-trigger fire.

---

## 15. Audio Architecture

### Threading model

- **Main thread:** Game sim; pushes `AudioEvent` to `crossbeam_channel`.
- **Audio thread:** Loop: mix music + SFX into buffer; rodio plays stream.

### Music

- Procedural **square + triangle** waves, 4 channels.
- Per-level track definition: BPM, pattern rows, transpose per level.
- Loop length: 64 rows; seamless loop.

### SFX queue (one-shots)

| Event | Sound |
|-------|-------|
| shoot | 880 Hz 50ms square |
| enemy_hit | 220 Hz 80ms noise burst |
| explosion | 110 Hz decay 200ms |
| powerup | arpeggio C-E-G 150ms |
| boss_intro | low sweep 500ms |
| boss_hit | 165 Hz 100ms |
| player_hit | 55 Hz 300ms |
| level_clear | fanfare pattern 2s |

### Level music mapping

| Levels | Track ID | BPM |
|--------|----------|-----|
| 1–2 | track_01 | 120 |
| 3–4 | track_02 | 128 |
| 5–6 | track_03 | 132 |
| 7–8 | track_04 | 140 |
| 9–10 | track_05 | 148 |

### Mute

- Atomic bool; audio thread outputs silence when set.
- Persist mute preference in `%APPDATA%/ascii-shooter/config.json`.

---

## 16. Game State Machine

```text
Boot (2s fake modem text)
  → Title (ANSI logo, attract mode after 30s idle)
    → Play (level N)
      → BossIntro (pan + taunt 3s)
        → BossFight
          → BossDefeated (explosion 2s + bonus tally)
            → LevelClear (warp FX 4s)
              → Play (level N+1)  OR  Victory (after level 10)
    → GameOver (life=0)
      → ContinuePrompt (10s window, 3 continues per game)
        → Play (same level, reset position) OR HighScore
          → Title
```

**Pause:** Freezes sim; overlay `--- PAUSED ---` row 11; audio ducks 50%.

---

## 17. Level Progression Table

| Lv | Name | Star speed | Spawn Δ | Max | Quota | Grunt | Weaver | Gunner | Tank | Mine | Obs % | Boss | Music | Perfect bonus |
|----|------|------------|---------|-----|-------|-------|--------|--------|------|------|-------|------|-------|---------------|
| 1 | SYSOP | 1,2,3 | 45 | 8 | 25 | 70 | 20 | 10 | 0 | 0 | 0.02 | sysop | t01 | 5000 |
| 2 | MODEM | 1,2,4 | 42 | 10 | 30 | 60 | 25 | 15 | 0 | 0 | 0.03 | modem | t01 | 5500 |
| 3 | BAUD | 2,3,4 | 40 | 10 | 35 | 50 | 25 | 20 | 5 | 0 | 0.04 | baud | t02 | 6000 |
| 4 | UPLOAD | 2,3,5 | 38 | 12 | 40 | 45 | 25 | 20 | 10 | 0 | 0.05 | upload | t02 | 6500 |
| 5 | WAREZ | 2,4,5 | 36 | 12 | 45 | 40 | 20 | 25 | 10 | 5 | 0.06 | warez | t03 | 7000 |
| 6 | ANSI | 3,4,6 | 34 | 14 | 50 | 35 | 20 | 25 | 15 | 5 | 0.07 | ansi | t03 | 7500 |
| 7 | RIP | 3,4,6 | 32 | 16 | 55 | 30 | 20 | 25 | 20 | 5 | 0.08 | rip | t04 | 8000 |
| 8 | PHREAK | 3,5,7 | 30 | 16 | 60 | 25 | 15 | 30 | 20 | 10 | 0.09 | phreak | t04 | 8500 |
| 9 | ROOT | 4,5,7 | 28 | 18 | 65 | 20 | 15 | 30 | 25 | 10 | 0.10 | root | t05 | 9000 |
| 10 | SYSADMIN | 4,6,8 | 26 | 20 | 70 | 15 | 10 | 30 | 30 | 15 | 0.12 | sysadmin | t05 | 10000 |

**Spawn Δ** = base spawn interval in ticks. Speed increases ~5% per level via star/enemy vy scaling factor `1.0 + (level-1)*0.05`.

---

## 18. Boss Roster

| Lv | ID | Name | Size | Frames | HP | Weak | Bonus | Attack pattern |
|----|-----|------|------|--------|-----|------|-------|----------------|
| 1 | sysop | The SysOp | 13×5 | 3 | 50 | eye O | 3000 | spray |
| 2 | modem | Modem King | 15×5 | 3 | 60 | dial O | 3500 | aimed |
| 3 | baud | Baud Beast | 15×6 | 4 | 70 | core ^ | 4000 | spray+spawn |
| 4 | upload | Upload U.F.O. | 17×6 | 4 | 85 | dome O | 4500 | sweep |
| 5 | warez | Warez Wolf | 17×7 | 4 | 100 | eye O | 5000 | spawn |
| 6 | ansi | ANSI Artillery | 19×7 | 4 | 115 | cannon O | 5500 | spray+aimed |
| 7 | rip | RIP Router | 19×8 | 4 | 130 | port O | 6000 | sweep+spawn |
| 8 | phreak | Phreak Phantom | 21×8 | 4 | 150 | mask O | 6500 | all three |
| 9 | root | Root Access | 21×9 | 4 | 175 | key O | 7500 | all three |
| 10 | sysadmin | Final SysAdmin | 23×9 | 5 | 200 | crown O | 10000 | phased (pattern rotates every 20s) |

### Boss ASCII layouts (frame 0 idle)

**Level 1 — The SysOp (13×5)**

```text
   /=====\
  |  O O  |
  |   ^   |
   \___/
```

**Level 5 — Warez Wolf (17×7)**

```text
      /\ /\
     |  O O |
    /|  ^  |\
   |  \___/  |
    \_______/
```

**Level 10 — Final SysAdmin (23×9)**

```text
       .-------.
      /  O   O  \
     |     ^     |
     |   \___/   |
    /|  ACCESS  |\
   |   DENIED    |
    \___________/
```

Full multi-frame art for all bosses: see [examples/bosses/](examples/bosses/).

---

## 19. Scoring Rules

| Event | Points |
|-------|--------|
| Grunt kill | 100 |
| Weaver kill | 150 |
| Gunner kill | 200 |
| Tank kill | 300 |
| Mine kill (before detonate) | 250 |
| Boss defeat bonus | See roster (3000–10000) |
| Perfect clear (no damage) | Level table bonus |
| Combo multiplier | ×1 at 0–2 kills/2s, ×2 at 3–5, ×3 at 6–8, ×4 at 9+ |
| Bomb kill | 50% base value |
| Powerup collect | 50 |
| Graze (phase 2) | 10 per bullet passed within 1 cell |

**Continue penalty:** −25% score multiplier for remainder of run (stacks once).

**High score:** Top 10 stored locally; initials entry 3 chars A–Z.

---

## 20. Content Authoring Workflow

1. **New enemy type:** Add entry to `content/enemies.yaml` (char, hp, speed, ai script name). Register AI in engine only if new behavior—otherwise reuse `straight`, `weave`, `shooter`.
2. **New boss:** Create `content/bosses/{id}.yaml` with frames, hp, attacks, weak point. Add `boss_id` to level file.
3. **New level:** Copy `examples/level01.yaml` → `content/levels/levelNN.yaml`; adjust weights and quota.
4. **New FX:** Add template to `content/fx.yaml`; reference by name from enemy/boss death events.
5. **Validate:** Run `cargo run -- validate-content` (CLI subcommand scans YAML).

**Designer never touches Rust** except for genuinely new AI primitives (document in `docs/content-authoring.md`).

---

## 21. Project File/Folder Structure

```text
ascii-text-shooter/
├── Cargo.toml
├── README.md
├── docs/
│   ├── technical-plan.md          # this document
│   ├── content-authoring.md
│   └── collision-checklist.md
├── content/
│   ├── enemies.yaml
│   ├── fx.yaml
│   ├── levels/
│   │   ├── level01.yaml … level10.yaml
│   └── bosses/
│       ├── sysop.yaml … sysadmin.yaml
├── examples/                      # reference copies for authors
│   ├── level01.yaml
│   └── bosses/
│       └── sysop.yaml
├── assets/
│   └── title/logo.ascii           # boot screen art
├── src/
│   ├── main.rs
│   ├── game_loop.rs
│   ├── input.rs
│   ├── state/
│   │   ├── mod.rs
│   │   ├── boot.rs
│   │   ├── title.rs
│   │   ├── play.rs
│   │   ├── boss.rs
│   │   ├── level_clear.rs
│   │   ├── game_over.rs
│   │   └── high_score.rs
│   ├── world/
│   │   ├── mod.rs
│   │   ├── grid.rs
│   │   ├── entities.rs
│   │   ├── collision.rs
│   │   ├── spawner.rs
│   │   └── boss.rs
│   ├── render/
│   │   ├── mod.rs
│   │   ├── buffer.rs
│   │   ├── composite.rs
│   │   ├── ansi.rs
│   │   └── hud.rs
│   ├── audio/
│   │   ├── mod.rs
│   │   ├── chiptune.rs
│   │   └── sfx.rs
│   ├── content/
│   │   └── loader.rs
│   └── persist/
│       └── scores.rs
└── tests/
    ├── collision_test.rs
    ├── spawner_test.rs
    └── scoring_test.rs
```

---

## 22. Phased Implementation Milestones

### Phase 1 — MVP (week 1)

**Goal:** Playable single level, no boss, no audio.

- [ ] Terminal init, alt screen, hidden cursor, clean exit
- [ ] 60 Hz loop, player move + shoot
- [ ] Grunt enemies spawn and fall
- [ ] Collision, lives, game over
- [ ] Starfield layer 1
- [ ] HUD score + lives

**Acceptance:** 5 min playable session in Windows Terminal without flicker.

### Phase 2 — Vertical slice (week 2)

**Goal:** Level 1 complete with boss, SFX, powerups.

- [ ] All 5 enemy types
- [ ] Powerups G/H/S/B
- [ ] Boss sysop with intro/death
- [ ] Diff renderer stable
- [ ] Basic SFX + one music track
- [ ] Level quota → boss transition

**Acceptance:** Complete level 1 start to boss bonus with mute toggle.

### Phase 3 — Content complete (week 3)

**Goal:** All 10 levels and bosses loaded from YAML.

- [ ] Content loader + validator
- [ ] Levels 1–10 configs
- [ ] 10 boss art sets (3–5 frames each)
- [ ] Combo scoring, continues, high score file
- [ ] Boot + title sequence

**Acceptance:** Full 10-level run possible; high scores persist.

### Phase 4 — Polish (week 4)

**Goal:** Retro feel and phase-2 features.

- [ ] Warp transition, screen shake, color-cycle FX
- [ ] Formation waves (levels 5+)
- [ ] Obstacles, attract mode
- [ ] Achievement log, difficulty toggle
- [ ] QA matrix Windows Terminal / cmd

**Acceptance:** Feels "BBS arcade"; 30 FPS min render on low-end laptop.

### MVP cuts (if behind schedule)

- Defer formations, obstacles, graze, attract mode
- Reduce boss frame count to 2 (idle/death)
- Music: one track per 2 levels instead of unique

---

## 23. Testing Plan

### Unit tests

| Module | Cases |
|--------|-------|
| collision | bullet hits enemy; bomb radius; shield absorb; mine chain |
| spawner | weight distribution; quota countdown; max cap |
| scoring | combo tiers; bomb penalty; boss bonus |
| boss | weak point 2× damage; death transition |
| content | YAML parse; invalid char rejection |

### Manual QA checklist

- [ ] Windows Terminal full screen 80×24
- [ ] cmd.exe launch from double-click
- [ ] No cursor flash during play
- [ ] Pause/resume no input stuck keys
- [ ] Mute persists across sessions
- [ ] Boss fits playfield without clipping HUD
- [ ] High score survives restart
- [ ] Ctrl+C clean restore terminal state

### Regression risks (Windows)

- Legacy console ANSI off → detect and print enable instructions
- Focus loss → pause automatically
- Resize terminal → pause + warning

---

## 24. Known Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Terminal flicker | Unplayable | Diff render; cap writes; alternate buffer |
| Input latency | Sluggish feel | Non-blocking poll; move every tick responsive |
| Audio crackle on Windows | Immersion break | Dedicated thread; buffer size 2048 samples |
| ASCII art misalignment | Broken bosses | Validator checks row width consistency |
| Scope creep | Miss deadline | MVP cuts list; data-driven content |
| Mine explosion unfair | Rage quit | Telegraphed fuse blink `@` → `*` red |

---

## 25. Open Decisions

| Decision | Recommendation | Needs user? |
|----------|----------------|-------------|
| Grid 80×24 vs 80×30 | **80×24** locked | Optional confirm |
| Bullet chars | `!` up, `o`/`O` enemy | No |
| Continues | **3 per game** | Optional |
| Permadeath mode | Phase 2 difficulty flag | No |
| Unicode in logo | ASCII-only title; Unicode optional in README art | No |

---

## Appendix A — Opus Planning Prompt

The engineered prompt used to derive this plan is preserved in the project planning artifact. Re-run sections by asking: *"Expand section 17"* or *"Add boss frame layouts for level 6–9"*.

---

## Appendix B — Follow-Up Deliverables

See companion files:

- [content-schemas/level.schema.yaml](content-schemas/level.schema.yaml)
- [content-schemas/boss.schema.yaml](content-schemas/boss.schema.yaml)
- [examples/level01.yaml](examples/level01.yaml)
- [examples/bosses/sysop.yaml](examples/bosses/sysop.yaml)
- [collision-checklist.md](collision-checklist.md)
- [content-authoring.md](content-authoring.md)

---

## Appendix C — Title Screen Layout (80×24)

```text
Row 0-1:  HUD-style border (blue bg)
Row 3-8:  ASCII logo "ASCII SHOOTER" block letters
Row 10:   "PRESS ENTER TO START"
Row 12:   "ARROWS MOVE  SPACE FIRE  B BOMB"
Row 14:   "HIGH SCORE: 000000  ABC"
Row 22:   "(C) 1994 BBS GAMES SIMULATED"
```

Boot sequence (prior): 2s of fake modem lines at 2400 baud typing effect, then transition to title.

---

*End of technical plan.*
