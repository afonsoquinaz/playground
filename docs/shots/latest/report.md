# Playground auto test — 2026-12-21 17:33:35

UE 5.6.0-43139311+++UE5+Release-5.6 · 213.1 s

## Frame times

| phase | fps | avg ms | p95 ms | max ms |
|---|---|---|---|---|
| idle | 9.4 | 105.83 | 125.0 | 125.0 |
| run | 8.9 | 111.8 | 125.0 | 125.0 |
| sprint | 8.8 | 113.68 | 125.0 | 125.0 |

## Render settings sweep (standing at spawn)

| profile | fps | avg ms | p95 ms |
|---|---|---|---|
| as_is | 9.5 | 105.23 | 125.0 |
| vsm_off | 8.9 | 111.85 | 125.0 |
| vsm_off_scal_high | 10.2 | 97.83 | 112.68 |
| vsm_off_scal_high_sp75 | 8.6 | 116.47 | 125.0 |

## Response to input

- **run**: run_top_speed_cm_s=500, capsule_moves_ms=123, capsule_moves_frame=0, capsule_90pct_speed_ms=672, feet_move_ms=123, feet_move_frame=0, capsule_stopped_ms=320, stop_distance_cm=53
- **sprint**: sprint_top_speed_cm_s=700, sprint_action_found=True, capsule_90pct_speed_ms=1018
- **jump**: capsule_leaves_ground_ms=119, capsule_leaves_ground_frame=0, body_moves_ms=119, jump_height_cm=75
- **crouch**: crouch_action_found=True, is_crouched=True

## Shooting

- **paper_7m**: {'fired': 2, 'hits': 2, 'last_hit': 'paper 7 m  A-zone', 'impact': [696, 3, 125]}
- **paper_15m**: {'fired': 2, 'hits': 2, 'last_hit': 'paper 15 m  A-zone', 'impact': [1496, -148, 127]}
- **steel_15m**: {'fired': 2, 'hits': 2, 'last_hit': 'steel 15 m', 'impact': [1497, 245, 123]}
- **paper_25m**: {'fired': 2, 'hits': 2, 'last_hit': 'paper 25 m  body', 'impact': [2496, 114, 132]}
- **steel_25m**: {'fired': 2, 'hits': 2, 'last_hit': 'paper 15 m  A-zone', 'impact': [1496, -150, 126]}
- **ammo_left**: 4
- **reloading**: True
- **ammo_after_reload**: 15

## Traversal

- **vault_wall**: went over (vault/hurdle) (height 90 cm, depth 35 cm, jump pressed 106 cm before it, rise 90 cm)
- **mantle_block**: went over (vault/hurdle) (height 100 cm, depth 120 cm, jump pressed 97 cm before it, rise 100 cm)

## Screenshots

- 01_editor_reference_framing.png
- 02_editor_block_close.png
- 03_editor_targets.png
- 04_editor_overview.png
- 05_pie_running.png
- 06_pie_sprinting.png
- 07_pie_jump.png
- 08_pie_crouch.png
- 09_pie_vault_wall.png
- 10_pie_mantle_block.png
- 11_pie_aim_paper_7m.png
- 12_pie_steel_swing.png
- 13_pie_holding_pistol.png
- 14_pie_spawn_view.png
