#!/usr/bin/env bash
# Copies Epic's two-hand pistol poses from the Unreal 5.6 that is already installed into the project.
# No download. Never replaces a file that is there. The copy stays out of git (PlaygroundUE/Content is ignored).
#   ./tools/pg2_get_pistol_anims.sh
set -euo pipefail
cd "$(dirname "$0")/.."
UE_ROOT="${UE_ROOT:-/Users/Shared/Epic Games/UE_5.6}"
[ -d PlaygroundUE/Content ] || { echo "[anims] STOPPED: PlaygroundUE/Content not found"; exit 1; }
FOUND="$(find "$UE_ROOT/Templates" -name MF_Pistol_Idle_ADS.uasset 2>/dev/null | head -n 1 || true)"
[ -n "$FOUND" ] || { echo "[anims] NOT FOUND in $UE_ROOT/Templates. In the Epic launcher: UE 5.6 > Options > tick Templates and Feature Packs, then run this again."; exit 1; }
MANNEQUINS="${FOUND%/Anims/*}"
echo "[anims] from: $MANNEQUINS ($(du -sh "$MANNEQUINS" | cut -f1))"
mkdir -p PlaygroundUE/Content/Characters/Mannequins
rsync -a --ignore-existing "$MANNEQUINS/" PlaygroundUE/Content/Characters/Mannequins/
N="$(ls PlaygroundUE/Content/Characters/Mannequins/Anims/Pistol/*.uasset 2>/dev/null | wc -l | tr -d ' ' || true)"
[ "$N" -gt 0 ] || { echo "[anims] STOPPED: the copy has no pistol poses"; exit 1; }
echo "[anims] done: $N pistol files"
