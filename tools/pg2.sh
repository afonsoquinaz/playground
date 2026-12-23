#!/usr/bin/env bash
# Second look of the range. Works beside tools/pg.sh and changes nothing in it.   NOT TESTED on a Mac.
#   ./tools/pg2.sh test   build L_Range2, play it, photograph and measure every claim, commit and send the result
#   ./tools/pg2.sh look   open L_Range2 to play in; builds it only if it is not there yet
#   (the test always builds L_Range2 again from L_Range: changes made by hand in L_Range2 are lost)
set -uo pipefail
main() {
MODE="${1:-}"
case "$MODE" in look|test) ;; *) echo "usage: ./tools/pg2.sh look | test"; exit 2 ;; esac
REPO="$(cd "$(dirname "$0")/.." && pwd)"
PROJECT="$REPO/PlaygroundUE/PlaygroundUE.uproject"
UE="${UE_EDITOR:-/Users/Shared/Epic Games/UE_5.6/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor}"
SAVED="$REPO/PlaygroundUE/Saved"
OUT="$SAVED/pg2_test"                       # emptied by pg2_look_test.py itself when it starts
RESULTS="$REPO/docs/shots/range2"
LIMIT=$(( ${PG_TIME_LIMIT_MIN:-40} * 60 ))
say() { printf '\n[pg2] %s\n' "$*"; }
die() { printf '\n[pg2] STOPPED: %s\n' "$*"; exit 1; }
[ -f "$PROJECT" ] || die "project not found: $PROJECT"
[ -x "$UE" ] || die "Unreal Editor not found: $UE"
pgrep -f "UnrealEditor.*PlaygroundUE.uproject" >/dev/null && die "the editor is open with this project: quit it (Cmd+Q) and run this again"
cd "$REPO" || exit 1
mkdir -p "$SAVED"
export UE_PYTHONPATH="$REPO/unreal_scripts/startup" PG_START_DELAY=15
# The editor drops to 3 frames a second when it is not in front; this turns that off (two places, by version).
KEEP="-ini:EditorSettings:[/Script/UnrealEd.EditorPerformanceSettings]:bThrottleCPUWhenNotForeground=False"
KEEP2="-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.EditorPerformanceSettings]:bThrottleCPUWhenNotForeground=False"

if [ "$MODE" = look ]; then
  if [ -f "$REPO/PlaygroundUE/Content/Playground/Maps/L_Range2.umap" ]; then
    nohup "$UE" "$PROJECT" /Game/Playground/Maps/L_Range2 "$KEEP" "$KEEP2" >"$SAVED/pg2_look_output.txt" 2>&1 &
    say "the editor is opening L_Range2. Press Play."
    exit 0
  fi
  PG_RUN_SCRIPT="$REPO/unreal_scripts/pg2_look.py" nohup "$UE" "$PROJECT" "$KEEP" "$KEEP2" >"$SAVED/pg2_look_output.txt" 2>&1 &
  say "the editor is starting. When L_Range2 is open, press Play."
  exit 0
fi

RUN_LOG="$SAVED/pg2_editor_output.txt"
START=$(date +%s); DONE_AT=0
touch "$SAVED/pg2_started"
say "hands off the Mac (mouse too: a click fires the gun) until this ends, about 10 minutes"
PG_RUN_SCRIPT="$REPO/unreal_scripts/pg2_look_test.py" "$UE" "$PROJECT" "$KEEP" "$KEEP2" -stdout -FullStdOutLogOutput >"$RUN_LOG" 2>&1 &
PID=$!
while kill -0 "$PID" 2>/dev/null; do
  sleep 5; NOW=$(date +%s)
  [ "$OUT/DONE" -nt "$SAVED/pg2_started" ] && [ "$DONE_AT" = 0 ] && DONE_AT=$NOW
  if [ "$DONE_AT" != 0 ] && [ $(( NOW - DONE_AT )) -gt 90 ]; then say "test done, editor did not quit: closing it"; kill "$PID"; sleep 10; fi
  if [ $(( NOW - START )) -gt "$LIMIT" ]; then say "time limit reached: closing the editor"; kill "$PID"; sleep 10; fi
done
wait "$PID"; CODE=$?

# The repository is public: take the home folder and the user name out of every text file.
clean() { LC_ALL=C sed -e "s#$HOME#~#g" -e "s#$(id -un)#user#g"; }
mkdir -p "$RESULTS"
rm -f "${RESULTS:?}"/*.jpg "${RESULTS:?}"/report.md "${RESULTS:?}"/report.json "${RESULTS:?}"/log.txt
if [ "$OUT/progress.txt" -nt "$SAVED/pg2_started" ]; then
  for f in "$OUT"/shots/*.png; do
    [ -f "$f" ] && sips -s format jpeg -s formatOptions 85 -Z 1600 "$f" --out "$RESULTS/$(basename "${f%.png}").jpg" >/dev/null
  done
  for f in report.md report.json; do [ -f "$OUT/$f" ] && clean <"$OUT/$f" >"$RESULTS/$f"; done
fi
[ -f "$RESULTS/report.md" ] || echo "no report was made, see log.txt" >"$RESULTS/report.md"
{ echo "exit code $CODE"; cat "$OUT/progress.txt" 2>/dev/null
  echo "--- messages"; grep -E "\[pg2?\]|LogPython: (Error|Warning)|Traceback|Fatal|Assertion|rror:.*(PG2|Material)" "$RUN_LOG" | tail -n 300
  echo "--- end of the log"; tail -n 60 "$RUN_LOG"; } | clean >"$RESULTS/log.txt"
cat "$RESULTS/report.md"

git add docs/shots/range2
[ -f unreal_scripts/pg2_exposure.json ] && git add unreal_scripts/pg2_exposure.json
if git commit -q -m "Range look test $(date '+%Y-%m-%d %H:%M')"; then say "saved"; else say "nothing new to save"; fi
BRANCH="$(git rev-parse --abbrev-ref HEAD)"
# Never publish a branch that Afonso chose not to send in the save step.
if ! git ls-remote --exit-code --heads origin "$BRANCH" >/dev/null 2>&1; then
  say "saved here, NOT sent: branch $BRANCH was never sent. Tell Claude; the pictures are in docs/shots/range2"
elif git push -q origin "HEAD:$BRANCH"; then say "sent to branch $BRANCH"; else say "saved here but NOT sent (git push failed)"; fi
}
main "$@"; exit $?
