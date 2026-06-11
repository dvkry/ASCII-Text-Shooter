# Collision Edge-Case Checklist

Manual and automated test cases for ASCII Text Shooter collision resolution.

## Player bullets

| # | Scenario | Expected |
|---|----------|----------|
| 1 | Bullet hits grunt (1 HP) | Enemy destroyed, bullet gone, explosion FX, score +100 |
| 2 | Bullet hits tank (2 HP) first shot | Tank flashes, HP=1, bullet gone |
| 3 | Bullet hits tank second shot | Tank destroyed, score +300 |
| 4 | Bullet hits boss body (non-weak) | Boss HP−1, bullet gone, hit frame 8 ticks |
| 5 | Bullet hits boss weak point | Boss HP−2, weak char flashes red |
| 6 | Bullet hits obstacle `#` | Both destroyed |
| 7 | Two bullets same cell same tick | Both resolve; enemy HP decrements twice if applicable |
| 8 | Bullet at playfield top row (y=2) | Despawns next tick; no wrap |

## Enemy bullets

| # | Scenario | Expected |
|---|----------|----------|
| 9 | Hits player, no shield | Life−1, combo reset, invuln 60 ticks |
| 10 | Hits player, shield active | Shield−1, bullet gone, no life loss |
| 11 | Hits player during invuln | No effect |
| 12 | Hits obstacle | Obstacle damaged/destroyed |

## Player contact

| # | Scenario | Expected |
|---|----------|----------|
| 13 | Player overlaps enemy | Both destroyed if no shield; life−1; combo reset |
| 14 | Player overlaps powerup | Powerup collected; no life loss |
| 15 | Player overlaps mine `@` | Mine explodes OR contact damage (design: contact triggers fuse completion) |
| 16 | Player overlaps obstacle | Life−1 or shield; obstacle takes damage |

## Bomb (Chebyshev radius 2)

| # | Scenario | Expected |
|---|----------|----------|
| 17 | Bomb with 5 enemies in 5×5 | All destroyed, 50% score each |
| 18 | Bomb during boss fight | Boss HP reduced by 1 per occupied cell in radius |
| 19 | Bomb hits weak point in radius | Weak point cells count 2× damage each |
| 20 | Bomb with player at center | Player unharmed |
| 21 | Bomb destroys powerup in radius | Powerup destroyed, no collect |
| 22 | Bomb on cooldown | B key ignored |
| 23 | Bomb with 0 ammo | B key ignored |

## Mine explosion (radius 2)

| # | Scenario | Expected |
|---|----------|----------|
| 24 | Mine fuse expires | Area damage; chain to adjacent mines |
| 25 | Mine shot before fuse | Normal kill +250, no explosion |
| 26 | Player in mine blast radius | Life−1 unless shield |

## Simultaneous occupancy

| # | Scenario | Expected |
|---|----------|----------|
| 27 | Bullet and enemy enter same cell same tick | Collision resolves after both move; bullet wins priority |
| 28 | Two enemies spawn same cell | Spawner prevents; retry adjacent column |
| 29 | Boss segment and enemy bullet | Bullet hits boss segment |
| 30 | Player bullet and enemy bullet cross | Both destroyed (optional: allow pass-through—**v1: both destroy**) |

## Level / boss transitions

| # | Scenario | Expected |
|---|----------|----------|
| 31 | Kill quota met with bullets in flight | Boss waits until hostile count = 0 |
| 32 | Bomb during boss intro | Ignored (no bomb input in intro state) |
| 33 | Player dies during boss death anim | No life deduct; wait for anim complete |

## Scoring interactions

| # | Scenario | Expected |
|---|----------|----------|
| 34 | 3 kills within 2s | Combo ×2 applied |
| 35 | Hit taken | Combo reset to ×1 |
| 36 | Bomb kill during ×3 combo | 50% base × 3 multiplier |
| 37 | Perfect clear then hit on boss | Perfect bonus forfeited |

## Regression notes

- Verify all cases with shield = 0, 1, and 3 remaining.
- Boss weak point at `(anchor + offset)` must stay aligned when boss sweeps horizontally.
- Screen shake must not push entities outside grid bounds (clamp render offset only).
