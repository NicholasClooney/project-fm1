#!/bin/sh
# Import or update the Tidepool subtree as ONE squashed commit. Linear history: no merge commits, no
# `git subtree add/pull`. Never pushes and never adds a remote (it only fetches).
#   scripts/tidepool-import.sh <upstream repo url or path> <sha> [--dry-run]
# First run (no firmware/tidepool): the upstream tree at <sha> becomes firmware/tidepool, gitlinks included.
# Later runs: the upstream diff from the sha in the newest `Tidepool-Upstream:` trailer to <sha> is applied with a
# 3-way merge, so our own edits to files survive. Gitlinks (submodule pins) are not in that patch: only a pin that
# changed upstream OLD -> NEW is moved, and only when ours still equals OLD's. If we have moved a pin ourselves
# (the Bluetooth commit bumps base) and upstream moves it too, the script stops and says so.
set -eu
cd "$(dirname "$0")/.."
PREFIX=firmware/tidepool
REPO=${1:?usage: tidepool-import.sh <repo> <sha> [--dry-run]}
SHA=${2:?usage: tidepool-import.sh <repo> <sha> [--dry-run]}
DRY=${3:-}
TMP=$(mktemp -d "${TMPDIR:-/tmp}/tidepool-import.XXXXXX")
trap 'rm -rf "$TMP"' EXIT

[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "working tree not clean" >&2; exit 1; }
git fetch --no-tags --quiet "$REPO" "$SHA"
NEW=$(git rev-parse FETCH_HEAD)
SUBJ=$(git log -1 --format=%s "$NEW")

# "path sha" lines for the gitlinks of a commit's tree
gitlinks() { git ls-tree -r "$1" | awk '$1 == "160000" {print $4, $3}'; }
pin_of() { awk -v p="$2" '$1 == p {print $2; exit}' "$1"; }

# Upstream gitlinks become submodules in the root .gitmodules, under upstream's urls; a url we already have stays.
register_submodules() {
  git show "$NEW:.gitmodules" > "$TMP/gitmodules" 2>/dev/null || return 0
  git config -f "$TMP/gitmodules" --get-regexp '^submodule\..*\.path$' | while read -r key path; do
    name=${key#submodule.}; name=${name%.path}
    git config -f .gitmodules --get "submodule.$PREFIX/$path.url" >/dev/null 2>&1 && continue
    git config -f .gitmodules "submodule.$PREFIX/$path.path" "$PREFIX/$path"
    git config -f .gitmodules "submodule.$PREFIX/$path.url" "$(git config -f "$TMP/gitmodules" --get "submodule.$name.url")"
  done
  [ ! -f .gitmodules ] || git add .gitmodules
}

if [ ! -e "$PREFIX" ]; then
  [ "$DRY" = --dry-run ] && { echo "would import $NEW at $PREFIX"; exit 0; }
  git read-tree --prefix="$PREFIX/" "$NEW^{tree}"
  git checkout-index -a -q
  register_submodules
  git commit -q -F - <<MSG
feat(tidepool): import upstream Tidepool firmware as a squashed subtree

Source: $REPO
Upstream subject: $SUBJ

Tidepool-Upstream: $NEW

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
MSG
else
  # the newest import or update commit on this branch
  OLD=$(git log --format=%B --grep='^Tidepool-Upstream: ' | sed -n 's/^Tidepool-Upstream: //p' | head -1)
  [ -n "$OLD" ] || { echo "no Tidepool-Upstream trailer found" >&2; exit 1; }
  [ "$OLD" != "$NEW" ] || { echo "already at $NEW"; exit 0; }
  git cat-file -e "$OLD^{commit}" 2>/dev/null || git fetch --no-tags --quiet "$REPO" "$OLD"
  gitlinks "$OLD" > "$TMP/old.links"; gitlinks "$NEW" > "$TMP/new.links"
  git ls-files -s "$PREFIX" | awk '$1 == "160000" {print $4, $2}' | while read -r path sha; do echo "${path#"$PREFIX"/} $sha"; done > "$TMP/cur.links"
  # decide every pin first, so a conflict leaves the tree untouched
  : > "$TMP/pin.todo"
  cut -d' ' -f1 "$TMP/old.links" "$TMP/new.links" | sort -u > "$TMP/paths"
  while read -r path; do
    o=$(pin_of "$TMP/old.links" "$path"); n=$(pin_of "$TMP/new.links" "$path"); c=$(pin_of "$TMP/cur.links" "$path")
    [ "$o" != "$n" ] || continue
    [ "$c" != "$n" ] || continue             # already there
    if [ -n "$c" ] && [ "$c" != "$o" ]; then
      echo "conflict: $PREFIX/$path is pinned at $c here but at ${o:-nothing} upstream (now ${n:-removed}). Decide by hand." >&2
      exit 1
    fi
    echo "$path ${n:--}" >> "$TMP/pin.todo"
  done < "$TMP/paths"
  if [ "$DRY" = --dry-run ]; then
    echo "would update $OLD -> $NEW"; git diff --stat --ignore-submodules "$OLD" "$NEW"
    [ ! -s "$TMP/pin.todo" ] || { echo "pins to move:"; cat "$TMP/pin.todo"; }
    exit 0
  fi
  git diff --binary --full-index --ignore-submodules "$OLD" "$NEW" > "$TMP/update.patch"
  git apply --3way --index --directory="$PREFIX" "$TMP/update.patch" ||
    { echo "conflicts: resolve them, then commit with the trailer Tidepool-Upstream: $NEW" >&2; exit 1; }
  while read -r path n; do
    if [ "$n" = - ]; then
      git rm -q --cached -f "$PREFIX/$path"
      git config -f .gitmodules --remove-section "submodule.$PREFIX/$path" 2>/dev/null || true
    else
      git update-index --add --cacheinfo "160000,$n,$PREFIX/$path"
    fi
  done < "$TMP/pin.todo"
  register_submodules
  [ ! -f .gitmodules ] || git add .gitmodules
  git commit -q -F - <<MSG
chore(tidepool): update upstream Tidepool to $(git rev-parse --short "$NEW")

Source: $REPO
Upstream subject: $SUBJ

Tidepool-Upstream: $NEW

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
MSG
fi
git log -1 --oneline
