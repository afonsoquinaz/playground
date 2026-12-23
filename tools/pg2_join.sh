#!/usr/bin/env bash
# SECOND step on the Mac, only after tools/pg2_save_mac_work.sh: moves to the saved branch (same files,
# nothing rewritten) and adds the new files from claude/playground-best. Command: docs/MAC_ROUTINE.md.
set -Eeuo pipefail
say() { printf '\n[join] %s\n' "$*"; }
stop() { trap - ERR; say "STOPPED: $*"; exit 1; }
trap 'trap - ERR; say "STOPPED at line $LINENO. Copy this to Claude."; exit 1' ERR

main() {
cd "$(git rev-parse --show-toplevel)"
if pgrep -f "UnrealEditor.*PlaygroundUE.uproject" >/dev/null 2>&1; then stop "quit Unreal first."; fi
local g; g="$(git rev-parse --git-dir)"
if [ -e "$g/rebase-merge" ] || [ -e "$g/rebase-apply" ] || [ -e "$g/MERGE_HEAD" ] || [ -n "$(git ls-files -u)" ]; then
  stop "an earlier git merge or rebase is unfinished here. Tell Claude."; fi
SAVED="$(git for-each-ref --sort=-refname --format='%(refname:short)' 'refs/heads/mac/work-*' | sed -n 1p)"
if [ -z "$SAVED" ]; then stop "no saved branch. Run the save step first."; fi
# The folder must still hold exactly what was saved.
IDX="$(mktemp -d)/index"
FULL="mac/full-${SAVED#mac/work-}"
NOW="$(export GIT_INDEX_FILE="$IDX"; git read-tree HEAD; git add -A; git write-tree)"
if [ "$NOW" != "$(git rev-parse "$FULL^{tree}")" ]; then stop "files changed since the save. Run the save step again."; fi
if [ "$(git symbolic-ref -q HEAD || true)" != "refs/heads/$SAVED" ]; then
  git symbolic-ref HEAD "refs/heads/$SAVED"
  git reset -q
fi
# Unreal's own binary files were left out of the branch on purpose; anything else would be a surprise.
rest() { git status --porcelain -uall -z | tr '\0' '\n' | grep -vE '\.(uasset|umap|ubulk|uexp|fbx|wav|png|exr|hdr|tga|psd|mp4)$' || true; }
if [ -n "$(rest)" ]; then rest | sed -n 1,10p; stop "unexpected differences."; fi
if ! git merge --no-edit origin/claude/playground-best; then
  say "files changed on both sides:"; git diff --name-only --diff-filter=U
  git merge --abort || true
  if [ -z "$(rest)" ]; then stop "not joined, everything is as it was. Copy the lines above to Claude."
  else rest | sed -n 1,20p; stop "not joined, and the files above are left over. The saved work is safe. Copy this to Claude."; fi
fi
say "JOINED on $SAVED. Next: step 3."
}
main "$@"; exit $?
