# Playground auto test — 2026-12-21 17:44:36

UE 5.6.0-43139311+++UE5+Release-5.6 · 230.9 s

## Errors

- screenshot editor_targets produced no file
- side view failed:

## Frame times

| phase | fps | avg ms | p95 ms | max ms |
|---|---|---|---|---|
| idle | 8.4 | 118.62 | 125.0 | 125.0 |
| run | 8.0 | 125.0 | 125.0 | 125.0 |
| sprint | 8.4 | 118.69 | 125.0 | 125.0 |

## Render settings sweep (standing at spawn)

| profile | fps | avg ms | p95 ms |
|---|---|---|---|
| as_is | 16.7 | 59.88 | 65.38 |
| vsm_off | 16.6 | 60.11 | 63.67 |
| vsm_off_scal_high | 19.0 | 52.57 | 54.95 |
| vsm_off_scal_high_sp75 | 16.4 | 60.96 | 64.0 |

## Response to input

- **run**: run_top_speed_cm_s=500, capsule_moves_ms=330, capsule_moves_frame=0, capsule_90pct_speed_ms=667, feet_move_ms=330, feet_move_frame=0, capsule_stopped_ms=334, stop_distance_cm=50
- **sprint**: sprint_top_speed_cm_s=700, sprint_action_found=True, capsule_90pct_speed_ms=1079
- **jump**: capsule_leaves_ground_ms=337, capsule_leaves_ground_frame=0, body_moves_ms=337, jump_height_cm=3
- **crouch**: crouch_action_found=True, is_crouched=True

## Shooting

- **paper_7m**: {'fired': 2, 'hits': 2, 'last_hit': 'paper 7 m  A-zone', 'impact': [696, -1, 124]}
- **paper_15m**: {'fired': 2, 'hits': 2, 'last_hit': 'paper 15 m  A-zone', 'impact': [1496, -159, 129]}
- **steel_15m**: {'fired': 2, 'hits': 2, 'last_hit': 'steel 15 m', 'impact': [1497, 254, 125]}
- **paper_25m**: {'fired': 2, 'hits': 2, 'last_hit': 'paper 25 m  A-zone', 'impact': [2496, 107, 139]}
- **steel_25m**: {'fired': 2, 'hits': 1, 'last_hit': 'steel 25 m', 'impact': [2495, -300, 115]}
- **ammo_left**: 2
- **reloading**: True
- **ammo_after_reload**: 15

## Traversal

- **vault_wall**: went over (vault/hurdle) (height 90 cm, depth 35 cm, jump pressed 128 cm before it, rise 90 cm)
- **mantle_block**: went over (vault/hurdle) (height 100 cm, depth 120 cm, jump pressed 83 cm before it, rise 100 cm)

## Screenshots

- 01_editor_reference_framing.png
- 02_editor_block_close.png
- 03_editor_overview.png
- 04_pie_running.png
- 05_pie_sprinting.png
- 06_pie_jump.png
- 07_pie_crouch.png
- 08_pie_vault_wall.png
- 09_pie_mantle_block.png
- 10_pie_holding_pistol.png
- 11_pie_aim_paper_7m.png
- 12_pie_hud.png
- 13_pie_steel_swing.png
- 14_pie_spawn_view.png
