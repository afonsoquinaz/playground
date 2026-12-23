# Honest review against the reference

Compared: `docs/reference_look.webp` with the pictures in `docs/shots/latest` and with the fuller run in git
history (commit 9f7b771, 21 December, 14 pictures). In order of effect on a person who sees the game.

| # | What gives it away | Seen in | Cause | Status |
|---|---|---|---|---|
| 1 | An orange mannequin fills the picture | all | no soldier chosen yet | plan (a), needs Afonso: one free download |
| 2 | He never raises his arms; the gun hangs from an open hand and shots come from the hip | 10_holding_pistol, 11_aim | the sample has no weapon animation; the pistol is only attached to the wrist | code written, not compiled |
| 3 | Dark blue band above the horizon, like a sea | all | the height fog also covers the sky near the horizon. Its light colour was set to black, so what is left is one dark blue sky value. Measured: the band has 0.58 of the brightness of the sky above it, the reference 0.96 | new level, not run |
| 4 | Sky too dark and too blue, light flat and from behind | all | top of the picture is (109,149,184), reference (173,195,226). The sun stands behind the camera, so nothing has a shaded side | new level, not run |
| 5 | Two pyramids for mountains | all | they are cones | new level, not run |
| 6 | The ground burns out to white | 02_pie_sprinting | **the gun's flash**, see below | cause found; the fix belongs in the C++ on the Mac |
| 7 | Blocks look like boxes: straight edges, even colour | 02_editor_block_close | an engine cube with a repeating texture | new blocks made |
| 8 | Ground repeats, with swirls from a brush | all | one 2.5 m texture | new ground made |
| 9 | Slow: 16 to 19 pictures a second in the editor, standing still | log | see "Speed" | settings chosen, not measured |

## The white ground (6)

It is not the sun. The player carries a point light named `PG_MuzzleFlash` (listed in the report of commit 9f7b771).
In that picture there is a pool of light of about 5 m around the pistol, with the hottest edges on the gun hand, and the paper
target already has bullet holes, although this run stopped before its shooting test. Most likely
the mouse was clicked during the test, the gun fired, and the picture was taken in that moment. Two things make it that bad:

1. the light is far too strong this close to the ground;
2. the picture command holds the game still while it draws extra frames, so a flash of a few hundredths of a
   second stays on, and the automatic exposure reacts to it: everything outside the pool is at about half brightness.

A player would see it as a white blink on each shot. The intensity in the C++ is not visible from here. Fix, there:
`SetIntensityUnits(ELightUnits::Candelas)`, about 10 cd, `SetAttenuationRadius(400)`, no shadows, off after 0.04 s
by a timer that restarts with each shot. The new level also has a fixed exposure, so a flash can no
longer darken the rest. The new test takes one picture of the flash on purpose and fails above 2 % white.

## Speed (9)

Standing still, the editor drew 16 to 19 pictures a second in the last full run, and changing settings hardly moved it; why is open
(the settings tried included two that do nothing on an M1, below). The figures for idle, run and sprint (about 8) are cut off by Unreal
at 125 ms, so the truth there can be worse.
Two facts from Epic's pages for 5.6: **Nanite and virtual shadow maps do not run on an M1**, so their settings did nothing; and Lumen runs, but
costs a lot for a scene with one sun, one floor and a few boxes. The new test measures with a clock.

## What is already good

Running, sprinting, vaulting and climbing are Epic's recorded movements and look right. Hits register (9 of 10 at 7 to 25 m).
