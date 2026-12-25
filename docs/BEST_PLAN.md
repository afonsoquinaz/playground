# Plan to the best possible version

Checked on 23 December 2026. "Unverified" means that no page could confirm it. Nothing here costs money.

**Found on the way:** GitHub's free large-file allowance (LFS) of this account is used up, so `.uasset`, `.umap`, `.wav` and `.png` files cannot be sent.
The new files avoid it; Unreal's binary files stay on the Mac. No purchase is needed for this plan, but there is then no copy of them online.

## The order

1. Save the work on the Mac, join and run the new range test in one go (`docs/MAC_ROUTINE.md`).
2. Arms, hands, recoil, reload (b), and the gun flash.
3. The soldier (a). After the arms, because he copies their movement.
4. Sounds (c), camera (e), speed in a packaged build (f).

Each step ends with pictures from the test, and the next begins only when they are good.

## (a) The soldier: "Survivalist" by Slayver, free on Fab

[Listing](https://www.fab.com/listings/e1889c29-c104-4623-8239-4e11f8993215). It is the only free one found that has the
reference's clothes: olive jumper, plate carrier with straps and pouches, dark trousers, brown boots, black gloves, short dark hair.

| Source | At 2 to 4 m | In a game | Source files in this public repo | On an M1 | Onto the sample's skeleton |
|---|---|---|---|---|---|
| **Survivalist** (2020) | good from behind, middling face, hair painted on | yes | **no** | light, 18,000 triangles | older Epic skeleton; the sample ships a converter for it |
| Modern Insurgent 7 FREE | middling; soft vest, beret, bare hands | yes | no | light | same |
| Survival Character (Arberry) | best free head; leather jacket, no vest | yes | no | 97,000 triangles, 8K textures | yes |
| MetaHuman + a free tactical outfit | highest | yes | outfit no | **no**: Creator is not on the Mac in 5.6, and hair strands do not draw on an M1 | yes |
| Rocketbox soldier (Microsoft, MIT) | looks 15 years old (we rendered it) | yes | **yes** | light | needs work |
| Mixamo, Renderpeople | not judged | yes | no | | needs work |

- **Why not MetaHuman:** on a stronger machine it would be the answer. Epic's requirements say that an M1 cannot draw its hair,
  and list an M2 Ultra class machine as the minimum ([page](https://dev.epicgames.com/documentation/metahuman/metahuman-hardware-requirements-in-unreal-engine)).
- **Licence:** free "Personal" tier for people with under $100,000 a year in revenue ([page](https://dev.epicgames.com/documentation/en-us/fab/licenses-and-pricing-in-fab));
  the finished game may be sold. The files must stay out of this repo; `.gitignore` already keeps them out. The seller has marked it
  "NoAI": it must not be used to train or feed generative AI. Placing it in the game by script is not that, in our reading, but Afonso should know.
- **Risk:** the listing stops at Unreal 5.4, so 5.4 has to be picked when adding it to a 5.6 project (unverified on the Mac). If it fails: Modern Insurgent 7.
- **How:** copy the sample's `CBP_SandboxCharacter_UE4_Mannequin`, swap the mesh, tint the trousers grey.
- Clearly better but paid, not asked for: the same author's Modular Military 2 ($74.99).

## (b) Arms, hands, recoil, reload

**Poses:** Unreal 5.6 itself ships a two-hand pistol set in its templates (`MF_Pistol_Idle_ADS`, `MM_Pistol_Reload`, 40 more). It is already on the
Mac; `tools/pg2_get_pistol_anims.sh` copies it. Epic's licence allows use in a game. An older text of it also allowed passing template content on;
the current page could not be opened, so the files stay out of the repo.

**How they reach the body:** `mac_join/cpp/PGAimMeshComponent` (new, not compiled). The sample keeps its hidden body and its movement. A
visible copy takes that pose and adds, in this order: spine and arms turned to where the camera looks, right-hand fingers
on the grip, recoil as a spring, left hand fixed to the gun. The reload is Epic's animation, stretched to the weapon's reload time.
The sample's animation blueprint stays untouched. The soldier then copies this body.

**If it does not work:** generate a post-process animation blueprint from C++, as in the MIT-licensed
[gasp-overlay-playbook](https://github.com/leviclementino1-creator/gasp-overlay-playbook) (tested by its author only on 5.8 for Windows).

**Later:** Lyra (free, Epic) has aim poses to the left and right as well, for the carbine in the reference.

## (c) Sounds

In `assets_src/audio/recorded`, sources in `CREDITS.md`. Judged by measurement only: **someone has to listen.**

| Sound | Files | Judgement |
|---|---|---|
| 9 mm pistol, outdoors, from behind the shooter and from the front | 3 + 3 | good; do not mix the two sets |
| Slide, magazine in and out, dry fire, same pistol | 8 | very good |
| Wind, 24 s without a seam | 1 | good |
| Steel hits | 7 | fair, old film sound |
| Falling cases | 5 | weak |

Steps: keep the sample's own recordings; the free ones found were worse. Better cases (CC0) can be downloaded by hand from
[BigSoundBank](https://bigsoundbank.com/s1355.html), s1355 to s1360; its rules keep programs out.

## (d) Light, sky, horizon, ground, blocks: built

`unreal_scripts/pg2_look.py` makes a **new** level, `L_Range2`, from a copy of `L_Range`. Preview: `docs/shots/preview` (Blender, not Unreal).

- Sky, haze and hills use colours solved from the reference. Far ground turns into the exact colour of the sky at the horizon, so a band cannot appear.
  No fog and no sky simulation: cheaper as well.
- Sun from the left at 35 degrees, as in the reference: the block's front is in shade and the soldier's left side is lit.
- Fixed exposure. The test compares sky and ground with the reference and corrects it by itself.
- Blocks of 42,000 and 34,000 triangles with real chipped edges, rain stains and a damp foot. The sample's invisible blocks stay underneath, so vaulting should not change.

## (e) Camera and feel

After (b), because the framing depends on the arms. Starting values, to be tried in play:
aiming brings the camera from about 3 m to 1.4 m, 45 cm over the right shoulder, view from 90 to 65 degrees in 0.18 s;
each shot kicks the view 0.6 degrees up and it comes back in 0.25 s; sprint widens the view by 5 degrees. No screen shake.
Input must be measured in a packaged build; the old response times (113 to 337 ms) come from a slowed-down editor.

## (f) Speed on an M1

Target: 60 pictures a second in the packaged app at 1600 x 900, with the slowest 5 % under 20 ms. The editor is not judged: it draws its own windows
as well. `tools/pg2_speed.sh` packages the game, measures each cut alone and then adds them, best gain for the least visible
loss first, until the target is met. It reports whether the game code, the preparation of the picture or the graphics chip is the slow one.

Expected order, to be replaced by the measured one:

| Cut | Seen by a player | State |
|---|---|---|
| Packaged app instead of the editor | no | measured by the new script |
| Lumen off | hardly, in this scene | already off in the new level; its cost is measured on the old one |
| One captured sky instead of a new one each frame, no fog | no | done in the new level |
| 75 % resolution, scaled up by TSR | a little | measured |
| TAA instead of TSR (TSR is said to be slow on Apple chips; no M1 numbers found) | a little | measured |
| Shadows: 2 steps at 1024 instead of 3 | a little | measured |
| Distance field shade, contact shadows, motion blur | hardly | measured |
| Corner shade, bloom | a little | measured |
| 67, 60, 50 % resolution | clearly | only if the rest is not enough, and only if the graphics chip is the slow one |

If the game code turns out to be the slow one, none of these help. Then the work is in the sample's animation search and in how often
hidden bodies are updated, and the aiming body adds to it. **Measure again after the arms and after the soldier**: today's numbers have neither.
Virtual shadow maps and Nanite are not in the list because an M1 does not run them.

**The crash when quitting** cannot be judged without its report. Two known Metal faults of 5.6 were fixed in
[5.6.1](https://forums.unrealengine.com/t/5-6-1-hotfix-released/2639316) and [5.7.1](https://forums.unrealengine.com/t/5-7-1-hotfix-released/2681235);
whether ours is one of them is open. The Mac has 5.6.0. Suggestion: 5.6.1 after this round, no jump to a newer main version now.
