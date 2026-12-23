#!/usr/bin/env bash
# FIRST step on the Mac: save the work that is only there. Changes no file in the project folder.
# The command that runs it, before anything has been pulled, is in docs/MAC_ROUTINE.md.
#
# 1. a commit on its own new branch, made through a separate index: the files, the current branch and
#    the staging area stay as they are
# 2. a copy (tar) in ~/Playground-backups, outside git, with changed files of the sample as well
# 3. lists everything, looks for things that must not be public, and asks before sending
# Runs with the bash 3.2 of macOS.
set -Eeuo pipefail
say() { printf '\n[save] %s\n' "$*"; }
stop() { trap - ERR; say "STOPPED: $*"; exit 1; }
trap 'trap - ERR; say "STOPPED at line $LINENO. Nothing in the project folder was changed. Copy this to Claude."; exit 1' ERR

main() {
cd "$(git rev-parse --show-toplevel)"
if pgrep -f "UnrealEditor.*PlaygroundUE.uproject" >/dev/null 2>&1; then stop "quit Unreal first (Cmd+Q, save when asked), then run this again."; fi
local g; g="$(git rev-parse --git-dir)"
if [ -e "$g/rebase-merge" ] || [ -e "$g/rebase-apply" ] || [ -e "$g/MERGE_HEAD" ] || [ -n "$(git ls-files -u)" ]; then
  stop "an earlier git merge or rebase is unfinished here. Do not go on; tell Claude."; fi
STAMP="$(date +%Y%m%d-%H%M%S)"
BRANCH="mac/work-$STAMP"
TMP="$(mktemp -d)"
NOLFS=0
if ! git lfs version >/dev/null 2>&1 || [ -z "$(git config filter.lfs.clean || true)" ]; then NOLFS=1; fi

say "1/3 commit on $BRANCH"
STAGED="$(git write-tree)"
export GIT_INDEX_FILE="$TMP/index"
git read-tree HEAD
git add -A
FULL="$(git write-tree)"
# GitHub refuses new large files (LFS) for this account: its free allowance is used up. So Unreal's binary
# files stay out of the branch that is sent. They stay in the folder, in the copy and on mac/full-*.
git diff --cached --name-only -z --diff-filter=A HEAD | git check-attr --stdin -z filter |
  perl -0ne 'chomp; push @a,$_; if (@a==3) { print $a[0],"\0" if $a[2] eq "lfs"; @a=() }' >"$TMP/binary"
if [ -s "$TMP/binary" ]; then git update-index -z --force-remove --stdin <"$TMP/binary"; fi
TREE="$(git write-tree)"
unset GIT_INDEX_FILE
git branch "mac/full-$STAMP" "$(printf 'All work from the Mac, saved %s (stays on this Mac)\n' "$STAMP" | git commit-tree "$FULL" -p HEAD)"
git branch "$BRANCH" "$(printf 'Work from the Mac, saved %s\n' "$STAMP" | git commit-tree "$TREE" -p HEAD)"
if [ "$FULL" = "$(git rev-parse 'HEAD^{tree}')" ]; then say "git sees no uncommitted work here"; fi
if [ "$STAGED" != "$FULL" ] && [ "$STAGED" != "$(git rev-parse 'HEAD^{tree}')" ]; then
  git branch "mac/staged-$STAMP" "$(printf 'Staging area of the Mac, saved %s\n' "$STAMP" | git commit-tree "$STAGED" -p HEAD)"
  say "the staging area differed: kept on mac/staged-$STAMP (stays on this Mac)"
fi

BACKUP="$HOME/Playground-backups"
TAR="$BACKUP/playground-$STAMP.tar.gz"
say "2/3 copy to $TAR"
mkdir -p "$BACKUP"
# Files of the sample that were changed after the day it was installed (the day most of its files have).
# Git ignores them, so this copy is their only one.
: >"$TMP/sample"
if [ -d PlaygroundUE/Content ]; then
  find PlaygroundUE/Content -type f -not -path 'PlaygroundUE/Content/Playground/*' -not -name '.DS_Store' -print0 |
    perl -0ne 'chomp; my $m=(stat $_)[9]; my $d=int($m/86400); $n{$d}++; push @f,[$_,$d];
      END { my ($top)=sort { $n{$b}<=>$n{$a} } keys %n; for (@f) { print $_->[0],"\0" if $_->[1] > $top } }' >"$TMP/sample"
fi
SAMPLE_N="$(tr -cd '\0' <"$TMP/sample" | wc -c | tr -d ' ')"
SAMPLE_MB="$(perl -0ne 'chomp; $s+=-s $_; END { printf "%d", ($s||0)/1e6 }' "$TMP/sample")"
{ git diff --name-only -z --diff-filter=d HEAD
  git ls-files -z --others --exclude-standard
  for d in PlaygroundUE/Source PlaygroundUE/Config PlaygroundUE/Content/Playground PlaygroundUE/Plugins; do
    if [ -d "$d" ]; then find "$d" -type f -not -path '*/Binaries/*' -not -path '*/Intermediate/*' -print0; fi
  done
  for f in PlaygroundUE/*.uproject; do if [ -f "$f" ]; then printf '%s\0' "$f"; fi; done
  if [ "$SAMPLE_MB" -lt 2000 ]; then cat "$TMP/sample"; fi
} | perl -0ne 'print unless $seen{$_}++' >"$TMP/list"
if [ -s "$TMP/list" ]; then
  tar -czf "$TAR" --null -T "$TMP/list"
  tar -tzf "$TAR" >/dev/null
  say "copy made and read back: $(tr -cd '\0' <"$TMP/list" | wc -c | tr -d ' ') files, $(du -h "$TAR" | cut -f1)"
else say "nothing to copy"; fi
if [ "$SAMPLE_N" != 0 ]; then
  if [ "$SAMPLE_MB" -lt 2000 ]; then say "$SAMPLE_N changed files of the sample ($SAMPLE_MB MB) are in the copy, not in git"
  else say "NOT COPIED: $SAMPLE_N files of the sample look changed ($SAMPLE_MB MB, too many). Tell Claude."; fi
fi
if [ -n "$(git stash list)" ]; then say "there is also stashed work. It stays where it is; tell Claude:"; git stash list; fi
OTHER="$(git log --branches --not --remotes "$BRANCH" --format='%h %D %s' | grep -v 'mac/' || true)"
if [ -n "$OTHER" ]; then say "commits on other branches that were never sent. They stay where they are; tell Claude:"; printf '%s\n' "$OTHER"; fi

say "3/3 what would be sent. This repository is PUBLIC:"
git -c core.quotepath=off diff --stat=120 HEAD "$BRANCH" | cat
if [ -s "$TMP/binary" ]; then say "$(tr -cd '\0' <"$TMP/binary" | wc -c | tr -d ' ') Unreal binary files are not sent (they stay here and in the copy)"; fi
BAD=0
report() { if [ -n "$2" ]; then BAD=1; say "$1"; head -n 20 <<<"$2" || true; fi; }
NAMES="$(git -c core.quotepath=off log --format= --name-only --diff-filter=d "$BRANCH" --not --remotes | sort -u)"
report "content that is not ours:" "$(grep -E '^"?PlaygroundUE/Content/' <<<"$NAMES" | grep -vE '^"?PlaygroundUE/Content/Playground/' || true)"
report "files that look like keys:" "$(grep -iE '(^|/)(\.env[^/]*|[^/]*\.(pem|key|p12|mobileprovision)|id_rsa[^/]*|credentials[^/]*)"?$' <<<"$NAMES" || true)"
report "text that looks like a key in:" "$(git grep -lIE '(BEGIN [A-Z ]*PRIVATE KEY|sk-[A-Za-z0-9_-]{20}|gh[pousr]_[A-Za-z0-9]{20}|AKIA[0-9A-Z]{16}|([Pp]assword|[Ss]ecret|[Aa]pi_?[Kk]ey|[Tt]oken) *[=:] *.?[A-Za-z0-9_/+-]{16})' "$BRANCH" -- PlaygroundUE tools unreal_scripts || true)"
report "files over 50 MB:" "$(git ls-tree -r -l "$BRANCH" | awk '$4+0 > 50000000 {print $4, $5}')"
if [ "$NOLFS" = 1 ]; then BAD=1; say "Git LFS is not set up here, so large files would go in the wrong way."; fi
if [ "$BAD" = 1 ]; then stop "the work is SAVED on this Mac, but NOT SENT because of the lines above. Copy them to Claude before the next step."; fi
printf '\nSend this list to the public repository on GitHub? Type yes: '
ANSWER=no
read -r ANSWER || true
if [ "$ANSWER" = yes ]; then
  if git push -u origin "$BRANCH"; then say "SAVED and SENT: $BRANCH"; else stop "saved on this Mac, but sending failed: $BRANCH"; fi
else say "SAVED on this Mac, not sent: $BRANCH. The next steps will not send it either (the old ./tools/pg.sh test would)."; fi
}
main "$@"; exit $?
