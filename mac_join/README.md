# To join with the C++ that exists only on the Mac (for Claude)

Not compiled, not tested. Written without seeing the weapon code, so names there are guesses until the saved branch can be read.

1. Copy `cpp/PGAimMeshComponent.h` and `.cpp` into the game module's folder in `PlaygroundUE/Source` (next to PGShooting).
   In its `.Build.cs` add `"AnimationCore"` and `"AnimGraphRuntime"` to the private modules.
2. Where the weapon gives the player the pistol, after the pistol is attached:
   ```cpp
   UPGAimMeshComponent* Body = NewObject<UPGAimMeshComponent>(Character, TEXT("PG_Body"));
   Body->AimPose    = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Characters/Mannequins/Anims/Pistol/MF_Pistol_Idle_ADS.MF_Pistol_Idle_ADS"));
   Body->ReloadAnim = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Characters/Mannequins/Anims/Pistol/MM_Pistol_Reload.MM_Pistol_Reload"));
   Body->TakeOver(Character);
   ```
   A packaged game finds these only if they are cooked: hold them in a `UPROPERTY` of a placed actor or add the folder to
   "Additional Asset Directories to Cook".
3. Right mouse button: `SetAiming(true/false)`. Each shot: `Kick()`. Reload: `PlayReload(reload time)`.
4. Fit the pistol **once**, in the aim pose, not in the idle pose: the old grip fit used an open hand. The test's pictures
   `aim_hands`, `aim_hands_front`, `aim_side` decide.
5. Gun flash: values in `docs/REVIEW.md`, "The white ground".
6. Sounds are imported to `/Game/Playground/Range2/Sounds` under their file names. Shots: a random one of `S_Pistol_Shot_01..03`, never the same
   twice in a row, pitch 0.97 to 1.03; `_Front_` only for a listener in front of the gun.
7. The test finds the weapon by the component names `PG_Pistol` and `PG_MuzzleFlash`, reads bones from the character's own mesh, and so must
   read them from `PG_Body` once that exists (`G.mesh` in `unreal_scripts/pg2_look_test.py` already prefers it).

Check before the first build: `MM_Pistol_Reload` must not be additive (`IsValidAdditive()`); if it is, the arms break during the reload.
If the soldier hangs on the old body as a separate actor and not as a mesh, `TakeOver` does not see it and both bodies show.

What to doubt first if it looks wrong: the pose needs the sample's skeleton to accept Epic's template skeleton
(`compatible_pistol_poses` in `pg2_look.py`); the soldier's converter must read its parent mesh (moved from the old body to the new one in `TakeOver`).
