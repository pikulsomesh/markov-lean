# Sourced by the scripts that read results off a branch. The old result branches were deleted on 2026-12-22; each
# one that held anything not on main is kept as the tag archive/<branch name, slashes as dashes>.

# remote_ref <branch>: the full ref on origin that holds <branch>'s files: the branch itself while it exists (a new
# run pushes it again), else its archive tag. Fails when origin has neither.
remote_ref() {
  local ref
  for ref in "refs/heads/$1" "refs/tags/archive/$(printf '%s' "$1" | tr / -)"; do
    if git ls-remote --exit-code origin "$ref" >/dev/null 2>&1; then printf '%s\n' "$ref"; return 0; fi
  done
  return 1
}

# fetch <branch> <dest> <regex>: the files of <branch> (or its archive tag) whose path matches <regex>, extracted
# under <dest>; prints the sha
fetch() {
  local dest="$2" re="$3" ref f files=()
  ref="$(remote_ref "$1")" || { echo "no branch $1 on origin and no archive tag for it" >&2; return 1; }
  git fetch --quiet --depth 1 origin "$ref" || { echo "cannot fetch $ref" >&2; return 1; }
  while IFS= read -r f; do files+=("$f"); done < <(git ls-tree -r --name-only FETCH_HEAD | grep -E "$re" || true)
  [ ${#files[@]} -gt 0 ] || { echo "$ref has no files matching $re" >&2; return 1; }
  mkdir -p "$dest"
  git archive FETCH_HEAD -- "${files[@]}" | tar -x -C "$dest"
  git rev-parse FETCH_HEAD
}
