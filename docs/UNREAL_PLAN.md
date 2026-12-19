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

## Notes
- The browser prototype (Three.js) in this repo was stopped early. It is kept for reference
  only.
