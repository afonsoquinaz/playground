#!/usr/bin/env bash
# Packages the game and measures every cut for the M1.   NOT TESTED on a Mac.
#   ./tools/pg2_speed.sh            after ./tools/pg2.sh test (it needs L_Range2)
#   ./tools/pg2_speed.sh again      measure the app that is already packaged
set -uo pipefail
main() {
REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO" || exit 1
UE_ROOT="${UE_ROOT:-/Users/Shared/Epic Games/UE_5.6}"
PY="$UE_ROOT/Engine/Binaries/ThirdParty/Python3/Mac/bin/python3"; [ -x "$PY" ] || PY=python3
PACK="$REPO/PlaygroundUE/Saved/pg2_packaged"
RESULTS="$REPO/docs/shots/speed"
say() { printf '\n[speed] %s\n' "$*"; }
die() { say "STOPPED: $*"; exit 1; }
[ -f PlaygroundUE/Content/Playground/Maps/L_Range2.umap ] || die "L_Range2 is not there yet. Run ./tools/pg2.sh test first."
pgrep -f "UnrealEditor.*PlaygroundUE.uproject" >/dev/null && die "quit Unreal first (Cmd+Q)."
if [ "${1:-}" != again ]; then
  say "packaging (the first time can take an hour; the Mac may be used for light things)"
  mkdir -p "$PACK"
  "$UE_ROOT/Engine/Build/BatchFiles/RunUAT.sh" BuildCookRun -project="$REPO/PlaygroundUE/PlaygroundUE.uproject" -platform=Mac \
    -clientconfig=Development -build -cook -map=/Game/Playground/Maps/L_Range2+/Game/Playground/Maps/L_Range \
    -stage -pak -archive -archivedirectory="$PACK" -unattended -nop4 -utf8output >"$PACK/package_log.txt" 2>&1
  CODE=$?
  if [ "$CODE" != 0 ]; then grep -iE "error" "$PACK/package_log.txt" | tail -n 25; die "packaging failed (code $CODE). Copy the lines above to Claude."; fi
fi
APP="$(find "$PACK" -maxdepth 4 -name '*.app' -type d -prune | sed -n 1p)"
[ -n "$APP" ] || die "no packaged app found in $PACK"
EXE="$(find "$APP/Contents/MacOS" -type f -perm +111 2>/dev/null | sed -n 1p)"
[ -n "$EXE" ] || die "the app has no program inside: $APP"
command -v pmset >/dev/null && pmset -g batt | grep -q "Battery Power" && say "the Mac is on battery: plug it in, or the numbers are too low"
say "measuring: about 20 starts of the game, 15 to 25 minutes. Hands off; leave the game window in front."
"$PY" tools/pg2_speed.py "$EXE" "$RESULTS"; CODE=$?
cat "$RESULTS/report.md"
git add docs/shots/speed && git commit -q -m "Speed of the packaged app $(date '+%Y-%m-%d %H:%M')" || say "nothing new to save"
BRANCH="$(git rev-parse --abbrev-ref HEAD)"
if ! git ls-remote --exit-code --heads origin "$BRANCH" >/dev/null 2>&1; then say "saved here, NOT sent: this branch was never sent. Tell Claude."
elif git push -q origin "HEAD:$BRANCH"; then say "sent to branch $BRANCH"; else say "saved here but NOT sent"; fi
return "$CODE"
}
main "$@"; exit $?
