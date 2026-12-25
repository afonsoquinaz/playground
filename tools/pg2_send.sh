#!/usr/bin/env bash
# Commits and sends test results, and nothing else.   tools/pg2_send.sh "message" path [path...]
set -uo pipefail
main() {
cd "$(dirname "$0")/.." || exit 1
MSG="$1"; shift
PATHS="$(for p in "$@"; do [ -e "$p" ] && printf '%s\n' "$p"; done)"
[ -n "$PATHS" ] || { echo "[send] nothing to save"; exit 0; }
IFS='
'
git add -- $PATHS
git commit -q -m "$MSG" -- $PATHS || echo "[send] nothing new to save"
BRANCH="$(git rev-parse --abbrev-ref HEAD)"
git ls-remote --exit-code --heads origin "$BRANCH" >/dev/null 2>&1; CODE=$?
if [ "$CODE" = 2 ]; then echo "[send] NOT sent: this branch was never published. Results stay on this Mac."; exit 0; fi
if [ "$CODE" != 0 ]; then echo "[send] NOT sent: GitHub cannot be reached. Paste the same line again later (login: gh auth login)."; exit 0; fi
OTHER="$(git log --format= --name-only HEAD --not --remotes=origin | sort -u | grep -vE '^(docs/shots/(range2|speed)/|unreal_scripts/pg2_exposure\.json$|$)' || true)"
if [ -n "$OTHER" ]; then echo "[send] NOT sent: there is other unpublished work on this branch. Paste the routine's line to look at it first:"; printf '%s\n' "$OTHER" | sed -n 1,10p; exit 0; fi
if git push -q origin "HEAD:refs/heads/$BRANCH"; then echo "[send] results sent to $BRANCH"; else echo "[send] NOT sent (GitHub refused). Paste the same line again later."; fi
}
main "$@"; exit $?
