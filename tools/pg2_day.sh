#!/usr/bin/env bash
# The whole Mac routine in one go: save, ask, send, join, test. The line to paste is in docs/MAC_ROUTINE.md.
# It may be pasted again at any time: what is done and still true is skipped. Runs with the bash 3.2 of macOS.
#
# save   every file is kept twice before anything else happens: a branch mac/full-* that stays on this Mac, and
#        a copy in ~/Playground-backups. The project files, branch and staging area are not touched.
# send   ONE new commit on top of what is already public, so the list shown is exactly what gets published.
#        Only our own folders; no large, binary or suspicious file. Those are listed as "stays on this Mac".
# join   adds the new files from claude/playground-best; undoes itself on a conflict
# test   tools/pg2.sh test
set -Eeuo pipefail
STEP="start"
say() { printf '\n[playground] %s\n' "$*"; }
stop() { trap - ERR; printf '\n==================================================\nSTOPPED (%s): %s\nNothing is lost. Copy this to Claude.\n==================================================\n' "$STEP" "$*"; exit 1; }
trap 'stop "something unexpected went wrong; the lines above say what"' ERR
trap 'trap - ERR; printf "\n\nSTOPPED by you (%s). Nothing is lost: paste the same line again to go on.\n" "$STEP"; exit 130' INT
PUB="refs/remotes/origin/claude/playground-best"
TTY="${PG2_TTY:-/dev/tty}"
count() { tr -cd '\0' <"$1" | wc -c | tr -d ' '; }
on_remote() { [ -z "$(git rev-list -n 1 "$1" --not --remotes=origin)" ]; }

save() {
STEP="save"
export GIT_INDEX_FILE="$TMP/index"
git read-tree HEAD
git add -A
FULL="$(git write-tree)"
unset GIT_INDEX_FILE
local tar; tar="$(git config pg2.copy || true)"
if [ "$(git config pg2.saved || true)" = "$FULL" ] && [ -s "$tar" ]; then say "save: already done, nothing has changed since ($tar)"; return; fi
local stamp staged; stamp="$(date +%Y%m%d-%H%M%S)"
staged="$(git write-tree)"
git branch "mac/full-$stamp" "$(printf 'All work on the Mac, %s. Stays on this Mac.\n' "$stamp" | git commit-tree "$FULL" -p HEAD)"
if [ "$staged" != "$FULL" ] && [ "$staged" != "$(git rev-parse 'HEAD^{tree}')" ]; then
  git branch "mac/staged-$stamp" "$(printf 'Staging area on the Mac, %s. Stays on this Mac.\n' "$stamp" | git commit-tree "$staged" -p HEAD)"
fi
# Files of the sample are ignored by git. Keep those changed after it was installed (3 hours after the busiest hour).
: >"$TMP/sample"
if [ -d PlaygroundUE/Content ]; then
  find PlaygroundUE/Content -type f -not -path 'PlaygroundUE/Content/Playground/*' -not -name '.DS_Store' -print0 |
    perl -0ne 'chomp; my $h=int((stat $_)[9]/3600); $n{$h}++; push @f,[$_,$h];
      END { my ($top)=sort { $n{$b}<=>$n{$a} } keys %n;
        for (@f) { print $_->[0],"\0" if $_->[1] > $top+3 or $_->[0] =~ m{/(__ExternalActors__|__ExternalObjects__|Developers)/} } }' >"$TMP/sample"
fi
local mb; mb="$(perl -0ne 'chomp; $s+=-s $_; END { printf "%d", ($s||0)/1e6 }' "$TMP/sample")"
{ git diff --name-only -z --diff-filter=d HEAD
  git ls-files -z --others --exclude-standard
  for d in PlaygroundUE/Source PlaygroundUE/Config PlaygroundUE/Content/Playground PlaygroundUE/Plugins; do
    if [ -d "$d" ]; then find "$d" -type f -not -path '*/Binaries/*' -not -path '*/Intermediate/*' -print0; fi
  done
  for f in PlaygroundUE/*.uproject; do if [ -f "$f" ]; then printf '%s\0' "$f"; fi; done
  if [ "$mb" -lt 3000 ]; then cat "$TMP/sample"; fi
} | perl -0ne 'print unless $seen{$_}++' >"$TMP/list"
mkdir -p "$HOME/Playground-backups"
tar="$HOME/Playground-backups/playground-$stamp.tar.gz"
if [ -s "$TMP/list" ]; then
  if ! tar -czf "$tar.part" --null -T "$TMP/list" || ! tar -tzf "$tar.part" >/dev/null; then stop "the copy could not be written. Is the disk full? $(df -h "$HOME" | tail -n 1)"; fi
else tar -czf "$tar.part" -C "$TMP" list; fi
mv "$tar.part" "$tar"
git config pg2.copy "$tar"
git config pg2.saved "$FULL"
say "save: $(count "$TMP/list") files kept in $tar ($(du -h "$tar" | cut -f1)) and on the local branch mac/full-$stamp"
if [ "$mb" -ge 3000 ]; then say "TELL CLAUDE: $(count "$TMP/sample") files of the sample look changed ($mb MB). Too many, not in the copy."; fi
if [ -n "$(git stash list)" ]; then say "tell Claude: there is also stashed work. It stays where it is:"; git stash list; fi
}

# Writes the tree that may be published to SENDTREE, and what stays here to $TMP/held.
choose() {
STEP="choose what to send"
if on_remote HEAD; then BASE="$(git rev-parse HEAD)"
elif git merge-base --is-ancestor "$PUB" HEAD; then BASE="$(git rev-parse "$PUB")"
else
  BASE=""
  for c in $(git rev-list --first-parent HEAD); do if on_remote "$c"; then BASE="$c"; break; fi; done
  if [ -z "$BASE" ]; then stop "this folder shares nothing with the repository on GitHub"; fi
fi
export GIT_INDEX_FILE="$TMP/send"
git read-tree "$FULL"
git diff --cached --name-only -z --diff-filter=d "$BASE" >"$TMP/new"
: >"$TMP/held"; : >"$TMP/why"
hold() { printf '%s\0' "$1" >>"$TMP/held"; printf '  %s   (%s)\n' "$1" "$2" >>"$TMP/why"; }
local key='BEGIN [A-Z ]*PRIVATE KEY|sk-[A-Za-z0-9_-]{20}|gh[pousr]_[A-Za-z0-9]{20}|github_pat_|AKIA[0-9A-Z]{16}|([Pp]assw(or)?d|[Ss]ecret|[Aa][Pp][Ii]_?[Kk]ey|[Tt]oken)["'"'"']? *[=:] *.?[A-Za-z0-9_/+-]{12}'
local who='[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}|/Users/[A-Za-z0-9._-]+|/home/[A-Za-z0-9._-]+'
while IFS= read -r -d '' f; do
  case "$f" in
    PlaygroundUE/Source/*|PlaygroundUE/*.uproject|tools/*|unreal_scripts/*|docs/*|assets_src/*|mac_join/*) ;;
    *) hold "$f" "stays out of the public repository"; continue ;;
  esac
  if [ "$(git check-attr filter -- "$f" | sed 's/.*: //')" = lfs ]; then hold "$f" "binary file, no room on GitHub"; continue; fi
  if [ "$(git cat-file -s ":$f")" -gt 10000000 ]; then hold "$f" "larger than 10 MB"; continue; fi
  if printf '%s' "$f" | grep -qiE '(^|/)(\.env[^/]*|[^/]*\.(pem|key|p12|p8|mobileprovision)|id_rsa[^/]*|credentials[^/]*)$'; then hold "$f" "looks like a key"; continue; fi
  git cat-file blob ":$f" >"$TMP/blob"
  if grep -qaE "$key" "$TMP/blob"; then hold "$f" "may contain a password or key"; continue; fi
  # Only lines that are new: what is public already is not news.
  git diff --cached --no-ext-diff --text -U0 "$BASE" -- "$f" | grep -a '^+' >"$TMP/added" || true
  if LC_ALL=C grep -aoE "$who" "$TMP/added" | grep -vE '^/Users/Shared$|^git@|noreply@|@example\.' | grep -q .; then hold "$f" "contains an e-mail address or a home folder"; fi
done <"$TMP/new"
# Held files go back to how the public version has them, or out if it has none.
while IFS= read -r -d '' f; do
  if git cat-file -e "$BASE:$f" 2>/dev/null; then git reset -q "$BASE" -- "$f"; else git update-index --force-remove -- "$f"; fi
done <"$TMP/held"
SENDTREE="$(git write-tree)"
unset GIT_INDEX_FILE
}

move_and_send() {
local branch; branch="$(git symbolic-ref -q --short HEAD || true)"
STEP="move to the working branch"
case "$branch" in mac/work-*) ;; *) branch="" ;; esac
if [ -z "$branch" ] || [ "$SENDTREE" != "$(git rev-parse 'HEAD^{tree}')" ]; then
  local stamp; stamp="$(date +%Y%m%d-%H%M%S)"
  local parent="$BASE"
  branch="mac/work-$stamp"
  git branch "$branch" "$(printf 'Work from the Mac, %s\n' "$stamp" | git commit-tree "$SENDTREE" -p "$parent")"
  # Same files in the folder; only git's idea of the current branch changes. All older commits stay on their branches.
  git symbolic-ref HEAD "refs/heads/$branch"
fi
git reset -q
only_held
BRANCH="$branch"
STEP="ask"
if ! git diff --quiet "$PUB" HEAD 2>/dev/null && ! on_remote HEAD; then
  say "These files would be published. The repository is PUBLIC:"
  git -c core.quotepath=off diff --stat=110 "$BASE" HEAD | cat
  if [ -s "$TMP/why" ]; then say "These stay on this Mac (in the copy as well):"; sed -n 1,40p "$TMP/why"
    [ "$(wc -l <"$TMP/why")" -le 40 ] || echo "  ... and $(( $(wc -l <"$TMP/why") - 40 )) more"; fi
  printf '\nPublish the first list, and afterwards the test pictures and the report? Type yes or no: '
  local answer=no
  read -r answer <"$TTY" || true
  if [ "$answer" = yes ]; then SENT=yes; push_branch; else SENT=no; say "not sent. The test still runs, and everything stays on this Mac."; fi
elif git ls-remote --exit-code --heads origin "$BRANCH" >/dev/null 2>&1; then SENT=yes
else SENT=yes; push_branch; fi
}

push_branch() {
STEP="send"
if ! git push -q -u origin "$BRANCH"; then stop "saved, but GitHub did not accept it. If it asks for a login: run  gh auth login  and paste the same line again"; fi
say "sent: $BRANCH"
}

# After moving, git may only see the files that were held back on purpose.
only_held() {
git status --porcelain -uall --no-renames -z | perl -0ne 'chomp; print substr($_,3),"\0"' >"$TMP/now"
perl -0e 'open H,"<",$ARGV[0]; while(<H>){chomp;$h{$_}=1} open N,"<",$ARGV[1]; while(<N>){chomp; print "$_\n" unless $h{$_}}' "$TMP/held" "$TMP/now" >"$TMP/odd"
if [ -s "$TMP/odd" ]; then sed -n 1,10p "$TMP/odd"; stop "the files above are not as expected"; fi
}

join() {
STEP="join"
if git merge-base --is-ancestor "$PUB" HEAD; then say "join: already done"; return; fi
if ! git merge -q --no-ff --no-edit "$PUB"; then
  local both; both="$(git diff --name-only --diff-filter=U || true)"
  git merge --abort 2>/dev/null || true
  only_held
  if [ -n "$both" ]; then printf '%s\n' "$both"; stop "both sides changed the files above. Not joined, everything is as it was"; fi
  stop "git could not join, the lines above say why. Everything is as it was"
fi
say "join: done"
if [ "$SENT" = yes ]; then push_branch; fi
}

main() {
cd "$(git rev-parse --show-toplevel)"
TMP="$(mktemp -d)"
if pgrep -f "UnrealEditor.app/Contents/MacOS/UnrealEditor" >/dev/null 2>&1; then stop "Unreal is open. Quit it (Cmd+Q, save if it asks) and paste the same line again"; fi
local g; g="$(git rev-parse --git-dir)"
if [ -e "$g/rebase-merge" ] || [ -e "$g/rebase-apply" ] || [ -e "$g/MERGE_HEAD" ] || [ -n "$(git ls-files -u)" ]; then stop "an older git merge or rebase was never finished here"; fi
if [ -z "$(git config user.name || true)" ] || [ -z "$(git config user.email || true)" ]; then stop "git does not know who you are on this Mac"; fi
if command -v caffeinate >/dev/null; then caffeinate -dims -w $$ & fi
save
choose
move_and_send
join
if [ "${PG2_NO_TEST:-}" = 1 ]; then return; fi
STEP="pistol poses"
POSES="there"
./tools/pg2_get_pistol_anims.sh || POSES="MISSING (see above; the range test does not need them)"
STEP="test"
if ! ./tools/pg2.sh test; then stop "the test did not finish properly"; fi
printf '\n==================================================\nDONE. Saved, joined, tested.\nPistol poses: %s\nResults: %s\n%s\n==================================================\n' "$POSES" \
  "$(sed -n 's/^RESULT: //p' docs/shots/range2/report.md | sed -n 1p)" \
  "$( if [ "$SENT" = yes ]; then echo 'Tell Claude: the Mac is done.'; else echo 'Nothing was sent. Tell Claude, and look at docs/shots/range2/index.html.'; fi )"
}
main "$@"; exit $?
