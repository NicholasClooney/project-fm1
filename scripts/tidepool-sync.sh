#!/bin/sh
# Rebuild the fork's main as upstream main plus our Tidepool commits, then force-push it (with a lease).
#   scripts/tidepool-sync.sh            export and push
#   DRY_RUN=1 scripts/tidepool-sync.sh  export and `git push --dry-run`
#   TIDEPOOL_FORK_URL  push URL (default git@github.com:NicholasClooney/fork-tidepool-fm1.git; CI uses a deploy key)
# Picks every commit on main's first-parent history that touches firmware/tidepool, except imports (those carry a
# `Tidepool-Upstream:` trailer), oldest first. Needs full history. Never touches other branches of the fork.
set -eu
cd "$(dirname "$0")/.."
FORK_URL=${TIDEPOOL_FORK_URL:-git@github.com:NicholasClooney/fork-tidepool-fm1.git}
PICKS=
for c in $(git rev-list --reverse --first-parent HEAD -- firmware/tidepool); do
  git log -1 --format=%B "$c" | grep -q '^Tidepool-Upstream: ' && continue
  PICKS="$PICKS $c"
done
[ -n "$PICKS" ] || { echo "no Tidepool commits to export" >&2; exit 1; }
TIDEPOOL_BASE=main TIDEPOOL_EXPORT=scratch/tidepool-export scripts/tidepool-export.sh sync $PICKS
EXPECT=$(git ls-remote "$FORK_URL" refs/heads/main | cut -f1)
[ -n "$EXPECT" ] || { echo "fork has no main" >&2; exit 1; }
cd scratch/tidepool-export
git push ${DRY_RUN:+--dry-run} --force-with-lease="refs/heads/main:$EXPECT" "$FORK_URL" sync:refs/heads/main
