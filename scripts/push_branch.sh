#!/usr/bin/env bash
# Push result files from this working tree to a results branch of the GitHub repo, from a fresh clone in /tmp,
# so this tree (and main) are never touched:
#
#   scripts/push_branch.sh <branch> <file or folder> [more ...]
#
# The branch is created from main the first time and added to afterwards (never force-pushed). Paths keep their
# place in the repo, e.g. data/expert/labels.csv lands at data/expert/labels.csv on the branch.
set -euo pipefail
cd "$(dirname "$0")/.."
[ $# -ge 2 ] || { echo "usage: $0 <branch> <file or folder> [more ...]" >&2; exit 2; }
branch="$1"; shift
for f in "$@"; do [ -e "$f" ] || { echo "no $f here; nothing pushed" >&2; exit 1; }; done
url="$(git remote get-url origin)"
tmp="/tmp/push-${branch//\//-}"
rm -rf "$tmp"
git clone --quiet --depth 50 --no-single-branch "$url" "$tmp"
src="$PWD"
(
  cd "$tmp"
  if git ls-remote --exit-code --heads origin "$branch" >/dev/null 2>&1; then
    git checkout --quiet -B "$branch" "origin/$branch"
  else
    git checkout --quiet -b "$branch" origin/main
  fi
  for f in "$@"; do
    mkdir -p "$(dirname "$f")"
    rm -rf "./$f"
    cp -R "$src/$f" "./$f"
    git add -f -- "$f"
  done
  if git diff --cached --quiet; then
    echo "nothing new to push to $branch"
  else
    git commit --quiet -m "Update $* ($(date '+%Y-%m-%d %H:%M'))"
    git push --quiet -u origin "$branch"
    echo "pushed to $branch: $*"
  fi
)
rm -rf "$tmp"
