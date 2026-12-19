#!/bin/sh
# Export chosen commits of firmware/tidepool onto the real upstream revision, as a local branch ready to push to
# a fork. NEVER pushes, never adds a remote to this repo, never opens a pull request: it prints the push command.
#   scripts/tidepool-export.sh <branch> <monorepo commit>...
#   TIDEPOOL_UPSTREAM  upstream repo (default https://github.com/pjh-133/tidepool-fm1), fetched read-only
#   TIDEPOOL_FORK      the fork to push to later (default https://github.com/NicholasClooney/fork-tidepool-fm1);
#                      the pull request vehicle. Only printed, never contacted
#   TIDEPOOL_BASE      upstream full sha or ref (not starting with "-") to put the commits on (default: the sha in the newest Tidepool-Upstream
#                      trailer). `TIDEPOOL_BASE=main` exports onto upstream's current main
#   TIDEPOOL_EXPORT    scratch clone to build the branch in; must be a new or disposable folder under scratch/
#                      (default scratch/tidepool-export). It is deleted first, but only if this script made it (it holds a `.git/tidepool-export` marker)
# How: `git subtree split` rewrites firmware/tidepool's history so the folder is the root, then the chosen
# commits (matched by tree, not subject) are cherry-picked onto the sha in the newest `Tidepool-Upstream:` trailer.
set -eu
cd "$(dirname "$0")/.."
HERE=$PWD
PREFIX=firmware/tidepool
UP=${TIDEPOOL_UPSTREAM:-https://github.com/pjh-133/tidepool-fm1}
FORK=${TIDEPOOL_FORK:-https://github.com/NicholasClooney/fork-tidepool-fm1}
OUT=${TIDEPOOL_EXPORT:-scratch/tidepool-export}
BRANCH=${1:?usage: tidepool-export.sh <branch> <commit>...}
shift
[ $# -gt 0 ] || { echo "name at least one commit" >&2; exit 1; }
case "$OUT" in
  scratch/?*) case "$OUT" in *..*|*//*) echo "TIDEPOOL_EXPORT must be a plain path under scratch/" >&2; exit 1 ;; esac ;;
  *) echo "TIDEPOOL_EXPORT must be under scratch/ (got $OUT)" >&2; exit 1 ;;
esac
BASE=${TIDEPOOL_BASE:-$(git log --format=%B --grep='^Tidepool-Upstream: ' | sed -n 's/^Tidepool-Upstream: //p' | head -1)}
case "$BASE" in -*) echo "TIDEPOOL_BASE must not start with -" >&2; exit 1 ;; esac
[ -n "$BASE" ] || { echo "no Tidepool-Upstream trailer" >&2; exit 1; }

SPLIT=refs/tidepool-export/split
cleanup() { cd "$HERE"; git update-ref -d "$SPLIT" 2>/dev/null || true; }
trap cleanup EXIT
git update-ref -d "$SPLIT" 2>/dev/null || true
SPLIT_TIP=$(git subtree -q split --prefix="$PREFIX")
git update-ref "$SPLIT" "$SPLIT_TIP"

# the split commit whose tree is the chosen commit's firmware/tidepool tree, in the order given
PICKS=
for c in "$@"; do
  git diff --quiet "$c^" "$c" -- "$PREFIX" && { echo "$c does not touch $PREFIX" >&2; exit 1; }
  t=$(git rev-parse --verify "$c:$PREFIX") || { echo "$c has no $PREFIX" >&2; exit 1; }
  s=$(git log --reverse --format='%H %T' "$SPLIT" | awk -v t="$t" '$2 == t {print $1; exit}')
  [ -n "$s" ] || { echo "no split commit with the tree of $c" >&2; exit 1; }
  PICKS="$PICKS $s"
done

if [ -e "$OUT" ]; then
  [ -f "$OUT/.git/tidepool-export" ] || { echo "$OUT exists and is not an export folder from this script; remove it yourself" >&2; exit 1; }
  rm -rf "$OUT"
fi
mkdir -p "$OUT"
cd "$OUT"
git init -q .
touch .git/tidepool-export
git fetch -q --no-tags "$UP" "$BASE"
BASE=$(git rev-parse FETCH_HEAD)
git checkout -q -b "$BRANCH" FETCH_HEAD
git fetch -q --no-tags "$HERE" "$SPLIT"
for p in $PICKS; do git cherry-pick "$p" >/dev/null || { echo "cherry-pick $p failed" >&2; exit 1; }; done
echo "branch $BRANCH in $OUT, on upstream $BASE:"
git log --oneline "$BASE..$BRANCH"
echo "to publish later, with the user's approval: cd $OUT && git push $FORK $BRANCH"
