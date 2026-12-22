#!/usr/bin/env bash
# Fold an incoming result into the paper the same day (docs/ingest.md): fetch the branch it arrives on, run the
# analysis that already exists for it, then write LaTeX macros (paper/numbers/<result>.tex), the raw numbers
# (results/ingest/<result>/numbers.json) and a report of which numbers moved and where the old values are still
# typed in the paper (results/ingest/<result>/DIFF.md). Free: no API call, no key, nothing sent anywhere.
#
#   scripts/ingest.sh one-goal [DIR]   # one-goal judge: branch one-goal-labels (or DIR with labels.parquet,
#                                      #   sample.json) -> calibration one-goal + expert rescored with it
#   scripts/ingest.sh one-goal-bare [DIR]  # the same with theorem names hidden (view goal): branch
#                                      #   one-goal-bare-labels (GitHub runner, docs/archive/workflows/one-goal-run.yml)
#   scripts/ingest.sh goal-pass [CSV]  # goal-only expert pass: branch expert-labels-goal (or a labels.csv)
#                                      #   -> goal_pass
#   scripts/ingest.sh ai-cases [REF..] # AI vs human per judge: analysis folders on case-labels, mac-results and
#                                      #   claude/math-inc-results (Math Inc: analysis_extra*), later refs win
#   scripts/ingest.sh haiku-search [LABEL]  # Haiku proof search on research-project lemmas: branch
#                                      #   haiku-search-results, results/haiku_search/LABEL (default full)
#   scripts/ingest.sh expert           # first expert pass as committed (results/calibration/expert)
#   scripts/ingest.sh all              # every result whose branch exists, then results/ingest/SUMMARY.md
#   scripts/ingest.sh test             # the whole chain on simulated inputs in a scratch copy; paper untouched
#
# Settings: PY (.venv/bin/python, else python3), BOOT (bootstrap draws, analysis default), NO_TEX=1 (report only,
# paper/numbers untouched), PAPER (paper), KEEP_TMP=1.
# The pilot steps and Claude labels come from data/pilot3 (cloud) or results/pilot3/judge (Mac); when neither is
# here they are read from the mac-results branch into results/pilot3/judge (never committed).
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PY:-.venv/bin/python}"
[ -x "$PY" ] || PY="$(command -v python3)"
PAPER="${PAPER:-paper}"
TMP="$(mktemp -d)"
[ "${KEEP_TMP:-0}" = 1 ] || trap 'rm -rf "$TMP"' EXIT
boot=(); [ -n "${BOOT:-}" ] && boot=(--boot "$BOOT")
notex=(); [ "${NO_TEX:-0}" = 1 ] && notex=(--no-tex)
say() { printf '\n== %s\n' "$*"; }

has_ref() { git ls-remote --exit-code --heads origin "$1" >/dev/null 2>&1; }

# fetch <ref> <dest> <regex>: the files of <ref> whose path matches <regex>, extracted under <dest>; prints the sha
fetch() {
  local ref="$1" dest="$2" re="$3" files
  git fetch --quiet --depth 1 origin "$ref" || { echo "cannot fetch $ref" >&2; return 1; }
  mapfile -t files < <(git ls-tree -r --name-only FETCH_HEAD | grep -E "$re" || true)
  [ ${#files[@]} -gt 0 ] || { echo "$ref has no files matching $re" >&2; return 1; }
  mkdir -p "$dest"
  git archive FETCH_HEAD -- "${files[@]}" | tar -x -C "$dest"
  git rev-parse FETCH_HEAD
}

need_pilot() {
  [ -f data/pilot3/sample_steps.parquet ] && return 0
  [ -f results/pilot3/judge/sample_steps.parquet ] && return 0
  say "pilot steps and Claude labels from mac-results (not committed)"
  fetch mac-results . '^results/pilot3/judge/(labels|sample_steps)\.parquet$' >/dev/null
}

source_note() { mkdir -p "results/ingest/$1"; printf '%s\n' "${@:2}" > "results/ingest/$1/SOURCE.txt"; }

numbers() { "$PY" -m markov_lean.ingest numbers "$1" --paper "$PAPER" "${notex[@]}" "${@:2}"; }

do_expert() { say "expert (first pass)"; numbers expert; }

do_one_goal() {
  local src="${1:-}" sha="local"
  if [ -z "$src" ]; then
    has_ref one-goal-labels || { echo "no one-goal-labels branch yet (Mac: scripts/one_goal_judge.sh push)"; return 3; }
    sha="$(fetch one-goal-labels "$TMP/og" '^results/one_goal/[^/]+/(labels\.parquet|sample\.json|summary\.json|nim_stats\.json)$')"
    src="$(dirname "$(ls "$TMP"/og/results/one_goal/*/labels.parquet | head -1)")"
  fi
  [ -f "$src/labels.parquet" ] && [ -f "$src/sample.json" ] || { echo "no labels.parquet and sample.json in $src" >&2; return 1; }
  need_pilot
  local slug; slug="$(basename "$src")"
  say "one-goal: calibration one-goal on $src"
  "$PY" -m markov_lean.calibration one-goal --labels "$src/labels.parquet" --out "results/calibration/one_goal/$slug" "${boot[@]}" >/dev/null
  say "expert rescored with the one-goal judge as a labeller"
  "$PY" -m markov_lean.calibration expert --labels results/calibration/expert/labels.csv --one-goal "$src/labels.parquet" \
    --out results/calibration/expert "${boot[@]}" >/dev/null
  [ -f "$src/SIMULATED" ] && { cp "$src/SIMULATED" "results/calibration/one_goal/$slug/"; cp "$src/SIMULATED" results/calibration/expert/; }
  source_note one-goal "branch one-goal-labels $sha" "labels $src/labels.parquet"
  numbers one-goal --src "results/calibration/one_goal/$slug"
  numbers expert
}

do_one_goal_bare() {
  local src="${1:-}" sha="local"
  if [ -z "$src" ]; then
    has_ref one-goal-bare-labels || { echo "no one-goal-bare-labels branch yet (Actions: one-goal-run.yml)"; return 3; }
    sha="$(fetch one-goal-bare-labels "$TMP/ogb" '^results/one_goal/[^/]+_goal/(labels\.parquet|sample\.json|summary\.json|nim_stats\.json)$')"
    src="$(dirname "$(ls "$TMP"/ogb/results/one_goal/*_goal/labels.parquet | head -1)")"
  fi
  [ -f "$src/labels.parquet" ] && [ -f "$src/sample.json" ] || { echo "no labels.parquet and sample.json in $src" >&2; return 1; }
  need_pilot
  local slug; slug="$(basename "$src")"
  case "$slug" in *_goal) ;; *) slug="${slug}_goal" ;; esac
  say "one-goal-bare: calibration one-goal on $src"
  "$PY" -m markov_lean.calibration one-goal --labels "$src/labels.parquet" --out "results/calibration/one_goal/$slug" "${boot[@]}" >/dev/null
  [ -f "$src/SIMULATED" ] && cp "$src/SIMULATED" "results/calibration/one_goal/$slug/"
  source_note one-goal-bare "branch one-goal-bare-labels $sha" "labels $src/labels.parquet"
  numbers one-goal-bare --src "results/calibration/one_goal/$slug"
}

do_goal_pass() {
  local csv="${1:-}" sha="local"
  if [ -z "$csv" ]; then
    has_ref expert-labels-goal || { echo "no expert-labels-goal branch yet (Mac: scripts/expert_labels.sh goal-push)"; return 3; }
    sha="$(fetch expert-labels-goal "$TMP/gp" '^data/expert/goal_only/labels\.csv$')"
    csv="$TMP/gp/data/expert/goal_only/labels.csv"
  fi
  [ -f "$csv" ] || { echo "no $csv" >&2; return 1; }
  say "goal-pass: goal_pass on $csv"
  "$PY" -m markov_lean.goal_pass --goal-labels "$csv" --labels results/calibration/expert/labels.csv "${boot[@]}" >/dev/null
  [ "$csv" -ef data/expert/goal_only/labels.csv ] || cp "$csv" results/calibration/goal_only/labels.csv
  [ -f "$(dirname "$csv")/SIMULATED" ] && cp "$(dirname "$csv")/SIMULATED" results/calibration/goal_only/
  source_note goal-pass "branch expert-labels-goal $sha" "labels $csv"
  numbers goal-pass
}

do_ai_cases() {
  local refs=("$@") notes=() ref sha
  [ ${#refs[@]} -gt 0 ] || refs=(case-labels mac-results claude/math-inc-results)
  mkdir -p "$TMP/ac"
  for ref in "${refs[@]}"; do
    if [ -d "$ref" ]; then
      cp -r "$ref/." "$TMP/ac/"; notes+=("dir $ref"); continue
    fi
    has_ref "$ref" || { echo "no branch $ref; skipped"; continue; }
    if sha="$(fetch "$ref" "$TMP/ac" '^results/ai_vs_human_nim/[^/]+/analysis[^/]*/(ai_cases\.json|comparison\.csv|REPORT\.md|SIMULATED)$')"; then
      notes+=("branch $ref $sha")
    fi
  done
  say "ai-cases: $(cd "$TMP/ac" && ls -d results/ai_vs_human_nim/*/analysis* 2>/dev/null | tr '\n' ' ')"
  # keep the analysis folders the numbers came from (text-free: reports, per-case tables)
  if [ -d "$TMP/ac/results/ai_vs_human_nim" ]; then
    mkdir -p results/ingest/ai-cases/analyses
    (cd "$TMP/ac/results/ai_vs_human_nim" && find . -path '*/analysis*/*' -type f) | while read -r f; do
      mkdir -p "results/ingest/ai-cases/analyses/$(dirname "$f")"; cp "$TMP/ac/results/ai_vs_human_nim/$f" "results/ingest/ai-cases/analyses/$f"
    done
  fi
  source_note ai-cases "${notes[@]:-none}"
  numbers ai-cases --src "$TMP/ac"
}

do_haiku_search() {
  local label="${1:-full}" sha dest=results/ingest/haiku-search/reports c dirs=()
  has_ref haiku-search-results || { echo "no haiku-search-results branch yet (Actions: haiku-search.yml)"; return 3; }
  sha="$(fetch haiku-search-results "$TMP/hs" "^results/haiku_search/$label/[^/]+/(summary\.jsonl|cost\.json)\$")"
  rm -rf "$dest"; mkdir -p "$dest"
  for c in "$TMP"/hs/results/haiku_search/"$label"/*/; do
    c="$(basename "$c")"
    say "haiku-search: report on $c"
    "$PY" -m markov_lean.search.haiku_search report "$TMP/hs/results/haiku_search/$label/$c" >/dev/null
    mkdir -p "$dest/$c"; cp "$TMP/hs/results/haiku_search/$label/$c/report.json" "$dest/$c/"
    dirs+=("$TMP/hs/results/haiku_search/$label/$c")
  done
  say "haiku-search: pooled over ${#dirs[@]} cases"
  "$PY" -m markov_lean.search.haiku_search pool "$TMP/hs/pooled" "${dirs[@]}" >/dev/null
  mkdir -p "$dest/pooled"; cp "$TMP/hs/pooled/report.json" "$dest/pooled/"
  cp configs/haiku_search/run.env "$dest/run.env"
  source_note haiku-search "branch haiku-search-results $sha" "label $label" "budget configs/haiku_search/run.env"
  numbers haiku-search --src "$dest"
}

run_test() {
  # simulated end to end in a scratch worktree, so this tree's results and paper are untouched
  local wt="$TMP/wt" sim="$TMP/sim"
  git worktree add --quiet --detach "$wt" HEAD
  trap "git worktree remove --force '$wt' 2>/dev/null; rm -rf '$TMP'" EXIT
  cp -r src/markov_lean/. "$wt/src/markov_lean/" 2>/dev/null || true
  cp scripts/ingest.sh "$wt/scripts/ingest.sh"
  for p in data/pilot3 results/pilot3/judge; do [ -e "$p" ] && mkdir -p "$wt/$(dirname "$p")" && cp -rL "$p" "$wt/$p"; done
  (
    cd "$wt"
    export PYTHONPATH="$wt/src" NO_TEX=0 BOOT="${BOOT:-200}"
    "$PY" -m markov_lean.ingest simulate one-goal --out "$sim/og/stepfun-ai_step-5-preview" --fraction "${FRACTION:-0.4}"
    "$PY" -m markov_lean.ingest simulate goal-pass --out "$sim/gp" --fraction "${FRACTION:-0.6}"
    bash scripts/ingest.sh one-goal "$sim/og/stepfun-ai_step-5-preview"
    bash scripts/ingest.sh goal-pass "$sim/gp/labels.csv"
    if git ls-remote --exit-code --heads origin mac-results >/dev/null 2>&1; then
      mkdir -p "$sim/acsrc"
      git fetch --quiet --depth 1 origin mac-results
      git ls-tree -r --name-only FETCH_HEAD | grep -E '^results/ai_vs_human_nim/[^/]+/analysis_mixed/' \
        | xargs git archive FETCH_HEAD -- | tar -x -C "$sim/acsrc"
      "$PY" -m markov_lean.ingest simulate ai-cases --src "$sim/acsrc" --out "$sim/ac"
      bash scripts/ingest.sh ai-cases mac-results "$sim/ac"
    fi
    "$PY" -m markov_lean.ingest summary
    git status --short -- paper/numbers | sed 's/^/paper change (must be none for simulated inputs): /'
    [ -z "$(git status --short -- paper/numbers)" ] || { echo "simulated numbers reached paper/numbers" >&2; exit 1; }
    mkdir -p "${TEST_OUT:-/tmp/ingest-test}"; cp -r results/ingest/. "${TEST_OUT:-/tmp/ingest-test}/"
    echo "test reports copied to ${TEST_OUT:-/tmp/ingest-test}"
  )
}

case "${1:-}" in
  expert) do_expert ;;
  one-goal) do_one_goal "${2:-}" ;;
  one-goal-bare) do_one_goal_bare "${2:-}" ;;
  goal-pass) do_goal_pass "${2:-}" ;;
  ai-cases) shift; do_ai_cases "$@" ;;
  haiku-search) do_haiku_search "${2:-}" ;;
  all)
    do_one_goal || [ $? = 3 ]
    do_one_goal_bare || [ $? = 3 ]
    do_goal_pass || [ $? = 3 ]
    do_ai_cases
    do_haiku_search || [ $? = 3 ]
    do_expert
    "$PY" -m markov_lean.ingest summary ;;
  summary) "$PY" -m markov_lean.ingest summary ;;
  test) run_test ;;
  *) sed -n '2,20p' "$0"; exit 2 ;;
esac
