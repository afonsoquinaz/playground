#!/usr/bin/env bash
# Playground — one command for the Mac.
#
#   ./tools/pg.sh open   pull the latest scripts, open the editor on L_Range (rebuilt) and play yourself
#   ./tools/pg.sh test   pull, build, auto-play test with screenshots + measurements, quit the editor,
#                        then commit docs/shots/latest/ and push so Claude can read the results
#
# Override the engine path with UE_EDITOR=... if Unreal is installed elsewhere.
set -uo pipefail

# Everything is inside main(): bash reads the whole function before running it, so the
# git pull below can safely replace this file while it runs.
main() {
MODE="${1:-open}"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
PROJECT_DIR="$REPO/PlaygroundUE"
PROJECT="$PROJECT_DIR/PlaygroundUE.uproject"
UE="${UE_EDITOR:-/Users/Shared/Epic Games/UE_5.6/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor}"
TEST_OUT="$PROJECT_DIR/Saved/pg_test"
RESULTS="$REPO/docs/shots/latest"
LIMIT_MIN="${PG_TIME_LIMIT_MIN:-40}"

say() { printf '\n\033[1m[pg] %s\033[0m\n' "$*"; }
die() { printf '\n\033[31m[pg] %s\033[0m\n' "$*"; exit 1; }

[ -f "$PROJECT" ] || die "project not found: $PROJECT"
[ -x "$UE" ] || die "Unreal Editor not found: $UE (set UE_EDITOR=...)"
if pgrep -f "UnrealEditor.*PlaygroundUE.uproject" >/dev/null; then
  die "the editor is already open with this project: close it first (Cmd+Q), then run this again"
fi

cd "$REPO" || exit 1
BRANCH="$(git rev-parse --abbrev-ref HEAD)"
[ -z "${PG_UPDATED:-}" ] && say "updating scripts (git pull on $BRANCH)"
if [ -z "${PG_UPDATED:-}" ]; then
  git pull --rebase --autostash || say "git pull failed: continuing with the local scripts"
  # run the freshly pulled version of this script
  PG_UPDATED=1 exec bash "$REPO/tools/pg.sh" "$@"
fi

MAP_ARG=()
[ -f "$PROJECT_DIR/Content/Playground/Maps/L_Range.umap" ] && MAP_ARG=(/Game/Playground/Maps/L_Range)

case "$MODE" in
  open)
    say "opening the editor on L_Range (first time with the new materials: a few minutes of shader compiling)"
    # the startup hook (unreal_scripts/startup/init_unreal.py) runs build_range.py once the editor is idle;
    # -ExecutePythonScript is not used: it quits the editor as soon as the script returns
    UE_PYTHONPATH="$REPO/unreal_scripts/startup" PG_RUN_SCRIPT="$REPO/unreal_scripts/build_range.py" PG_START_DELAY=10 \
      nohup "$UE" "$PROJECT" ${MAP_ARG[@]+"${MAP_ARG[@]}"} >/dev/null 2>&1 &
    say "editor started. Press Play when it is ready. WASD move, Shift sprint, Space jump (near the wall or block: vault or climb)."
    ;;

  test)
    rm -rf "$TEST_OUT"
    RUN_LOG="$PROJECT_DIR/Saved/pg_editor_output.txt"
    mkdir -p "$PROJECT_DIR/Saved"
    say "running the automated test: hands off the Mac until it finishes (about 5-10 min; first run longer)"
    UE_PYTHONPATH="$REPO/unreal_scripts/startup" PG_RUN_SCRIPT="$REPO/unreal_scripts/auto_test.py" \
      "$UE" "$PROJECT" ${MAP_ARG[@]+"${MAP_ARG[@]}"} "-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.EditorPerformanceSettings]:bThrottleCPUWhenNotForeground=False" -stdout -FullStdOutLogOutput >"$RUN_LOG" 2>&1 &
    PID=$!
    START=$(date +%s)
    say "editor pid $PID — progress: tail -f PlaygroundUE/Saved/pg_test/progress.txt"
    while kill -0 "$PID" 2>/dev/null; do
      sleep 5
      if [ -f "$TEST_OUT/DONE" ] && [ $(( $(date +%s) - $(stat -f %m "$TEST_OUT/DONE") )) -gt 90 ]; then
        say "test finished but the editor did not quit: closing it"; kill "$PID" 2>/dev/null; sleep 5
      fi
      if [ ! -f "$TEST_OUT/progress.txt" ] && [ $(( $(date +%s) - START )) -gt 600 ]; then
        say "auto_test.py never started (startup hook did not run after 10 min): closing the editor"
        kill "$PID" 2>/dev/null; sleep 5
      fi
      if [ $(( $(date +%s) - START )) -gt $(( LIMIT_MIN * 60 )) ]; then
        say "time limit (${LIMIT_MIN} min) reached: closing the editor"; kill "$PID" 2>/dev/null; sleep 5
      fi
    done
    wait "$PID" 2>/dev/null; EXIT_CODE=$?
    say "editor closed after $(( ($(date +%s) - START) / 60 )) min (exit code $EXIT_CODE)"

    rm -rf "$RESULTS" && mkdir -p "$RESULTS"
    # Screenshots as JPEG (small, no Git LFS needed), longest side 1600 px.
    for f in "$TEST_OUT"/shots/*.png; do
      [ -f "$f" ] || continue
      sips -s format jpeg -s formatOptions 85 -Z 1600 "$f" --out "$RESULTS/$(basename "${f%.png}").jpg" >/dev/null
    done
    cp "$TEST_OUT"/report.md "$TEST_OUT"/report.json "$RESULTS"/ 2>/dev/null || echo "no report produced" > "$RESULTS/report.md"
    # Diagnostics. On the Mac the editor log is usually in ~/Library/Logs/Unreal Engine/, not Saved/.
    {
      echo "exit code: $EXIT_CODE"; echo "--- progress"; cat "$TEST_OUT/progress.txt" 2>/dev/null
      echo "--- editor stdout/stderr (tail)"; tail -n 150 "$RUN_LOG" 2>/dev/null
    } > "$RESULTS/run.txt"
    LOG="$(ls -t "$HOME/Library/Logs/Unreal Engine/PlaygroundUEEditor/"*.log "$PROJECT_DIR/Saved/Logs/"*.log 2>/dev/null | head -n 1)"
    if [ -n "$LOG" ]; then
      {
        echo "log: $LOG"
        echo "--- filtered"
        grep -E "\[pg\]|\[build_range\]|Error|Fatal|Assertion|Python|Traceback|Warning: .*(Material|Texture|Shader)" "$LOG" | tail -n 400
        echo "--- last 250 lines"
        tail -n 250 "$LOG"
      } > "$RESULTS/log.txt"
    fi
    CRASH="$(ls -td "$PROJECT_DIR/Saved/Crashes/"*/ "$HOME/Library/Logs/Unreal Engine/PlaygroundUEEditor/Crashes/"*/ 2>/dev/null | head -n 1)"
    if [ -n "$CRASH" ] && [ "$(stat -f %m "$CRASH")" -ge "$START" ]; then
      for f in "$CRASH"*.xml "$CRASH"*.log; do
        [ -f "$f" ] && tail -n 300 "$f" > "$RESULTS/crash_$(basename "$f").txt"
      done
    fi
    DIAG="$(ls -t "$HOME/Library/Logs/DiagnosticReports/"UnrealEditor* 2>/dev/null | head -n 1)"
    if [ -n "$DIAG" ] && [ "$(stat -f %m "$DIAG")" -ge "$START" ]; then
      head -n 200 "$DIAG" > "$RESULTS/crash_macos.txt"
    fi
    say "results in docs/shots/latest:"; ls "$RESULTS"
    say "progress:"; tail -n 15 "$TEST_OUT/progress.txt" 2>/dev/null || echo "(no progress.txt: auto_test.py never started)"
    say "last editor output:"; grep -vE "^\s*$" "$RUN_LOG" 2>/dev/null | tail -n 25

    git add "$RESULTS"
    if git diff --cached --quiet; then
      say "nothing new to commit"
    else
      git commit -q -m "Auto test results $(date '+%Y-%m-%d %H:%M')" \
        || die "git commit failed (first time? run: git config --global user.name \"Your Name\" and user.email)"
      say "committed"
      git pull --rebase --autostash -q || true
      if git push -q origin "HEAD:$BRANCH"; then
        say "pushed: tell Claude the test is done"
      else
        say "push failed (GitHub login?). Run: gh auth login   — then: git push"
      fi
    fi
    ;;

  *)
    die "usage: ./tools/pg.sh open | test"
    ;;
esac
}

main "$@"; exit $?
