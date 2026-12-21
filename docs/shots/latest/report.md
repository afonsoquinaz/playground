# Playground auto test — 2026-12-21 16:57:17

UE 5.6.0-43139311+++UE5+Release-5.6 · 165.6 s

## Frame times

| phase | fps | avg ms | p95 ms | max ms |
|---|---|---|---|---|
| idle | 17.1 | 58.58 | 65.03 | 125.0 |
| run | 17.3 | 57.83 | 61.22 | 63.96 |
| sprint | 17.0 | 58.85 | 62.48 | 64.92 |

## Render settings sweep (standing at spawn)

| profile | fps | avg ms | p95 ms |
|---|---|---|---|
| as_is | 17.3 | 57.82 | 63.01 |
| vsm_off | 17.4 | 57.53 | 61.15 |
| vsm_off_scal_high | 18.5 | 53.92 | 65.32 |
| vsm_off_scal_high_sp75 | 17.3 | 57.83 | 60.27 |

## Response to input

- **run**: run_top_speed_cm_s=500, capsule_moves_ms=58, capsule_moves_frame=0, capsule_90pct_speed_ms=575, feet_move_ms=113, feet_move_frame=1, capsule_stopped_ms=290, stop_distance_cm=55
- **sprint**: sprint_top_speed_cm_s=700, sprint_action_found=True, capsule_90pct_speed_ms=988
- **jump**: capsule_leaves_ground_ms=65, capsule_leaves_ground_frame=0, body_moves_ms=65, jump_height_cm=98
- **crouch**: crouch_action_found=True, is_crouched=True

## Traversal

- **vault_wall**: went over (vault/hurdle) (height 90 cm, depth 35 cm, jump pressed 137 cm before it, rise 90 cm)
- **mantle_block**: went over (vault/hurdle) (height 100 cm, depth 120 cm, jump pressed 144 cm before it, rise 100 cm)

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
- 11_pie_spawn_view.png
