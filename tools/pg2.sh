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
pgrep -f "UnrealEditor.app/Contents/MacOS/UnrealEditor" >/dev/null && die "Unreal is open: quit it (Cmd+Q) and run this again"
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
trap 'say "stopped by you: closing Unreal"; kill "$PID" 2>/dev/null; sleep 5; kill -9 "$PID" 2>/dev/null; exit 130' INT
end_it() { say "$1: closing Unreal"; kill "$PID" 2>/dev/null; for _ in 1 2 3 4 5 6; do sleep 5; kill -0 "$PID" 2>/dev/null || return; done; kill -9 "$PID" 2>/dev/null; }
while kill -0 "$PID" 2>/dev/null; do
  sleep "${PG2_POLL:-5}"; NOW=$(date +%s)
  [ "$OUT/DONE" -nt "$SAVED/pg2_started" ] && [ "$DONE_AT" = 0 ] && DONE_AT=$NOW
  if [ "$DONE_AT" != 0 ] && [ $(( NOW - DONE_AT )) -gt 90 ]; then end_it "test done, but Unreal did not quit"; break; fi
  if [ $(( NOW - START )) -gt "$LIMIT" ]; then end_it "time limit reached"; break; fi
done
wait "$PID" 2>/dev/null; CODE=$?
trap - INT

# The repository is public: take the home folder and the user name out of every text file.
clean() { LC_ALL=C grep -avE 'Log(Init|Online[A-Za-z]*|EOS[A-Za-z]*|Http|Analytics[A-Za-z]*|StudioTelemetry|CsvProfiler):|ComputerName|UserName|LoginId|MachineId|AccountId|DeviceId|SessionId|SessionID' | LC_ALL=C sed -e "s#$HOME#~#g" -e "s#$(id -un)#user#g"; }
mkdir -p "$RESULTS"
rm -f "${RESULTS:?}"/*.jpg "${RESULTS:?}"/report.md "${RESULTS:?}"/report.json "${RESULTS:?}"/log.txt "${RESULTS:?}"/index.html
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
# One page with every picture under its name, for looking at.
{ echo '<!doctype html><meta charset="utf-8"><title>Range test</title><style>body{font:16px sans-serif;margin:24px;background:#eee}figure{display:inline-block;width:47%;margin:1%}img{width:100%}pre{white-space:pre-wrap;background:#fff;padding:16px}</style><pre>'
  sed -e 's/&/\&amp;/g' -e 's/</\&lt;/g' "$RESULTS/report.md"; echo '</pre>'
  for f in "$RESULTS"/*.jpg; do [ -f "$f" ] && n="$(basename "$f")" && echo "<figure><img src=\"$n\"><figcaption>${n%.jpg}</figcaption></figure>"; done; } >"$RESULTS/index.html"
./tools/pg2_send.sh "Range look test $(date '+%Y-%m-%d %H:%M')" docs/shots/range2 unreal_scripts/pg2_exposure.json
command -v open >/dev/null && [ -t 1 ] && open "$RESULTS/index.html"
[ "$OUT/DONE" -nt "$SAVED/pg2_started" ]
}
main "$@"; exit $?
