#!/usr/bin/env bash
# Build an anonymized archive of the code for the double-blind submission
# (supplementary material, or an upload to anonymous.4open.science).
#
#   bash scripts/anon_export.sh                 # HEAD -> dist/markov-lean-anon.zip
#   REF=v0.1 OUT=dist/code.zip bash scripts/anon_export.sh
#   ANON_STRINGS="Full Name,username" bash scripts/anon_export.sh   # strings to scrub, instead of the defaults
#   KEEP=1 bash scripts/anon_export.sh          # keep the unpacked tree and print where it is
#
# Steps: `git archive $REF` (committed files only, so nothing untracked or ignored
# leaks in) into a temporary folder under code/; drop files that should not travel
# (paper/main.pdf, MAC_*.md, patches, any file with a home-folder path named after the
# author); replace the
# author's name, user name and repo URL with placeholders in every text file; then
# search the whole tree, binaries included, and stop without writing the zip if any
# identifying string is left.
#
# The identifying strings default to what the repo itself says: the author names in
# paper/main.tex and the owner and repo of every github.com/<owner>/<repo> URL
# (`python3 scripts/submission_check.py --print-identity` lists them). ANON_STRINGS
# (comma-separated) replaces the names and user names; ANON_EXTRA adds more.
#
# The repo's own name stays: it is also the package and CLI name, so replacing it
# would break the code. The script says how many files mention it; rename the zip
# (OUT=...) if the file name itself should not carry it.
#
# Nothing is uploaded; the zip is only written to $OUT.
set -euo pipefail
cd "$(dirname "$0")/.."

REF=${REF:-HEAD}
OUT=${OUT:-dist/markov-lean-anon.zip}
PY=${PY:-python3}
KEEP=${KEEP:-0}
PLACE_URL=${PLACE_URL:-https://anonymous.4open.science/r/ANONYMOUS}
PLACE_USER=${PLACE_USER:-anonymous-user}
PLACE_NAME=${PLACE_NAME:-Anonymous Author}
PLACE_PART=${PLACE_PART:-Anonymous}

command -v perl >/dev/null || { echo "anon_export: needs perl" >&2; exit 2; }
git rev-parse --verify --quiet "$REF^{commit}" >/dev/null || { echo "anon_export: no commit $REF" >&2; exit 2; }
rm -f "$OUT"   # never leave an older zip behind when this run stops

# ---- identifying strings ------------------------------------------------------------
names=() users=() urls=() repos=()
while IFS=$'\t' read -r kind value; do
  [ -n "${value:-}" ] || continue
  case "$kind" in
    names) names+=("$value") ;; users) users+=("$value") ;;
    urls) urls+=("$value") ;; repos) repos+=("$value") ;;
  esac
done < <(ANON_STRINGS= "$PY" scripts/submission_check.py paper --print-identity)
if [ -n "${ANON_STRINGS:-}" ]; then
  names=() users=()
  IFS=',' read -r -a names <<< "$ANON_STRINGS"
fi
if [ -n "${ANON_EXTRA:-}" ]; then
  IFS=',' read -r -a extra <<< "$ANON_EXTRA"
  names+=("${extra[@]}")
fi
parts=()
for n in "${names[@]}"; do
  for w in $n; do [ ${#w} -ge 4 ] && parts+=("$w"); done
done
needles=("${urls[@]}" "${names[@]}" "${users[@]}" "${parts[@]}")
if [ ${#needles[@]} -eq 0 ]; then
  echo "anon_export: no identifying strings found; set ANON_STRINGS" >&2
  exit 2
fi
echo "scrubbing: ${needles[*]}"

# ---- unpack -------------------------------------------------------------------------
tmp=$(mktemp -d "${TMPDIR:-/tmp}/anon_export.XXXXXX")
[ "$KEEP" = 1 ] || trap 'rm -rf "$tmp"' EXIT
git archive --format=tar --prefix=code/ "$REF" | tar -x -C "$tmp"
tree="$tmp/code"
cd "$tree"

# ---- drop ---------------------------------------------------------------------------
dropped=()
drop() { rm -f -- "$1"; dropped+=("$1  ($2)"); }
[ -f paper/main.pdf ] && drop paper/main.pdf "built paper"
for f in MAC_*.md; do [ -e "$f" ] && drop "$f" "machine notes"; done
while IFS= read -r -d '' f; do drop "${f#./}" "patch"; done \
  < <(find . -type f \( -name '*.patch' -o -name '*.diff' -o -path '*/patches/*' \) -print0)
# a personal path: a home folder named after the author (/Users/<name>, /home/<user>);
# made-up ones in tests (/Users/someone) stay
personal=""
for s in "${users[@]}" "${parts[@]}"; do personal+="${personal:+|}/Users/$s|/home/$s"; done
personal=${personal:-/Users/ANON_NO_MATCH}
while IFS= read -r -d '' f; do drop "${f#./}" "personal path"; done \
  < <(grep -rlIZiE -- "$personal" . || true)
find . -type d -empty -delete

pattern_file="$tmp/needles.txt"
printf '%s\n' "${needles[@]}" > "$pattern_file"

# ---- replace ------------------------------------------------------------------------
# order matters: URLs before the user name inside them, user names before name parts
export PLACE_URL PLACE_USER PLACE_NAME PLACE_PART
export ANON_URLS ANON_NAMES ANON_USERS ANON_PARTS
ANON_URLS=$(printf '%s\n' "${urls[@]}")
ANON_NAMES=$(printf '%s\n' "${names[@]}")
ANON_USERS=$(printf '%s\n' "${users[@]}")
ANON_PARTS=$(printf '%s\n' "${parts[@]}")
changed=()
while IFS= read -r -d '' f; do
  before=$(cksum < "$f")
  perl -0777 -i -pe '
    BEGIN {
      sub list { grep { length } split /\n/, ($ENV{$_[0]} // "") }
      @u = list("ANON_URLS"); @n = list("ANON_NAMES"); @s = list("ANON_USERS"); @p = list("ANON_PARTS");
    }
    for my $x (@u) { s{(?:https?://)?(?:www\.)?\Q$x\E(?:\.git)?}{$ENV{PLACE_URL}}gi }
    for my $x (@s) { s{(?:https?://)?(?:www\.)?github\.com/\Q$x\E\b}{$ENV{PLACE_URL}}gi }
    for my $x (@n) { s{\Q$x\E}{$ENV{PLACE_NAME}}gi }
    for my $x (@s) { s{\Q$x\E}{$ENV{PLACE_USER}}gi }
    for my $x (@p) { s{\Q$x\E}{$ENV{PLACE_PART}}gi }
  ' "$f"
  [ "$before" = "$(cksum < "$f")" ] || changed+=("${f#./}")
done < <(grep -rlIZiF -f "$pattern_file" . || true)

# ---- verify -------------------------------------------------------------------------
left=$(grep -rnaiF -f "$pattern_file" . | cut -c1-200 || true)
paths_left=$(grep -rnaiE -- "$personal" . | cut -c1-200 || true)

echo
echo "dropped ${#dropped[@]} file(s):"
for d in "${dropped[@]}"; do echo "  $d"; done
echo "scrubbed ${#changed[@]} file(s):"
for c in "${changed[@]}"; do echo "  $c"; done
for r in "${repos[@]}"; do
  k=$(grep -rlaiF -- "$r" . | wc -l | tr -d ' ')
  echo "kept the repo name '$r' (package and CLI name) in $k file(s)"
done

if [ -n "$left" ] || [ -n "$paths_left" ]; then
  echo
  echo "anon_export: FAIL, identifying strings remain; no zip written:" >&2
  [ -n "$left" ] && printf '%s\n' "$left" | head -40 >&2
  [ -n "$paths_left" ] && printf '%s\n' "$paths_left" | head -20 >&2
  [ "$KEEP" = 1 ] && echo "tree kept at $tree" >&2
  exit 1
fi

# ---- zip ----------------------------------------------------------------------------
cd - >/dev/null
mkdir -p "$(dirname "$OUT")"
out_abs="$(cd "$(dirname "$OUT")" && pwd)/$(basename "$OUT")"
rm -f "$out_abs"
(cd "$tmp" && "$PY" -m zipfile -c "$out_abs" code)
n=$(cd "$tree" && find . -type f | wc -l | tr -d ' ')
echo
echo "wrote $OUT ($n files, $(du -h "$out_abs" | cut -f1)); no identifying string left"
[ "$KEEP" = 1 ] && echo "tree kept at $tree"
exit 0
