# Playground — Unreal Engine plan (v1)

Goal: a very realistic third-person playground. v1 = one excellent human character on an open
concrete shooting range: walk / run / sprint / crouch / jump, **vault over a box**, aim and shoot
at targets. Look reference: `docs/reference_look.webp`. Bar: AAA quality, "zero dog shit".

## Prerequisites (on the PC)
- Unreal Engine 5 (latest 5.x) via Epic Games Launcher.
- Windows: Visual Studio 2022 with "Game development with C++".
- Git LFS (`git lfs install`): `.uasset`/`.umap` are binary.

## Starting point
Create the project from Epic's free **Game Animation Sample Project** (Fab). It already has:
motion-matching locomotion with hundreds of mocap animations, and traversal (vault / hurdle /
mantle) driven by Chooser tables + motion warping. That covers "excellent character +
animations + vault a box" from day one; we customise instead of building from scratch.

## Milestones
1. **Project + repo:** create the project from the sample in this repo folder; add an Unreal
   `.gitignore` (Binaries, Intermediate, Saved, DerivedDataCache) and `.gitattributes` with LFS for
   `*.uasset *.umap *.fbx *.wav *.png *.exr`. Commit.
2. **Level `L_Range`:** a big flat weathered-concrete pad stretching to the horizon, with
   expansion joints (Megascans/Fab concrete, Nanite). A cast-concrete block about 1 m tall and
   2.5 m long near spawn for the vault. Paper silhouette targets on wooden 2x4 stands at 7, 15
   and 25 m; a few steel plates. Lighting: Sky Atmosphere, Directional Light as the sun
   (late morning), Volumetric Clouds off or thin, Exponential Height Fog for the horizon haze,
   Lumen GI and reflections, Virtual Shadow Maps. Distant mountain silhouettes.
3. **Character look:** a realistic soldier (MetaHuman or a Fab character) retargeted onto the
   sample's UE5 mannequin skeleton (IK Retargeter): olive shirt, plate carrier, cargo pants,
   boots, gloves.
4. **Weapon:** pistol first (Poly Haven "Service Pistol", CC0, is in
   `public/assets/weapons/service_pistol/`), carbine with red dot later. Enhanced Input:
   RMB aim (over-the-shoulder camera), LMB fire, R reload. Hitscan line trace, recoil,
   Niagara muzzle flash and impacts, decals, physics-swinging steel plates, MetaSounds
   gunshot with outdoor reflections.
5. **Polish:** camera spring-arm lag, aim offsets, footstep notifies per physical material, HUD
   (crosshair, ammo), screenshots of each milestone to `docs/shots/`.

## Now
- Review: `docs/REVIEW.md`. Plan: `docs/BEST_PLAN.md`. Steps on the Mac: `docs/MAC_ROUTINE.md`.

## Workflow on the Mac (M1, UE 5.6, Blueprint-only)
- `./tools/pg.sh open`: pull, open the editor on `L_Range` (rebuilt by `unreal_scripts/build_range.py`), play.
- `./tools/pg.sh test`: pull, build, then `unreal_scripts/auto_test.py` plays by itself through
  Enhanced Input injection (run, sprint, jump, crouch, vault, mantle), takes screenshots, measures
  frame times and input response, sweeps M1 render settings, quits, and pushes
  `docs/shots/latest/` (JPEGs + `report.md` + `log.txt`) for review.
- Real-texture materials come from Poly Haven (CC0), downloaded on demand by
  `unreal_scripts/pg_materials.py` into `third_party/` (git-ignored) and rebuilt only when that
  file changes. The Game Animation Sample content stays local (git-ignored).
- C++: Xcode 27 is outside UE 5.6's supported range, so v1 stays Blueprint + editor Python until
  the toolchain is sorted out.

## Notes
- The browser prototype (Three.js) in this repo was stopped early. It is kept for reference
  only.
