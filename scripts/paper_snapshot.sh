#!/usr/bin/env bash
# Freeze the numbers, tables and figures the paper prints into paper/snapshot/, so a fresh clone
# builds the same PDF the authors see (no red dashes, no synthetic previews).
#
#   bash scripts/paper_snapshot.sh            # write paper/snapshot/ from main alone
#   bash scripts/paper_snapshot.sh --check    # compare, write nothing
#   FROM_BRANCH=1 bash scripts/paper_snapshot.sh   # the older way: results/ of branch mac-results
#
# Why: `markov-lean paper` writes paper/figures/results_macros.tex, the table_*.tex bodies and the
# model figures from result folders, and none of those outputs is committed (paper/figures/ stays
# untracked on the machines that build the paper). paper/macros.tex and paper/results.tex fall back to
# paper/snapshot/ when paper/figures/ has no generated file, so a fresh clone and CI print the
# real numbers.
#
# Inputs (all committed on main; checked Dec 21: every one of the 678 macros and the five tables come out
# identical to the snapshot written from mac-results 0e7660f):
#   - results/ of main, with a results/pilot3 tree assembled from data/repro (pilot_report.json,
#     pilot_msm/, significance.json, pilot_judge_labels.parquet, pilot_steps.parquet: the same files
#     as mac-results results/pilot3) and results/ai_human/ai_human.json from data/repro/projects_fig
#   - the miniF2F search summaries results/mac_overnight_b64/minif2f/*/seed0/summary.jsonl
#   - data/repro/switches_a.json (the pilot switch run, byte-identical to
#     mac-results results/pilot3/switches/switches.json)
#   - FULL_RUN: the label-free Markov model fit on all LeanDojo train proofs, default
#     results/real-labelfree/full (full_report.json)
#   - PREMISE_RUN: the premise-label switch run on proofs of 8+ tactics, default
#     results/premise-switches/proofs_8plus/switches/train (switches.json)
# FROM_BRANCH=1 uses results/ of the archived mac-results branch instead (MAC_RESULTS_REF, default
# tag archive/mac-results; fetched if missing). Without FULL_RUN or PREMISE_RUN the macros that need them
# print red dashes; the script says which and refuses to write unless ALLOW_MISSING=1.
#
# Makes no API calls and downloads nothing (with FROM_BRANCH=1, only the archive/mac-results tag). Standard
# tools plus the markov-lean package (pip install -e ".[figures]").
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REF="${MAC_RESULTS_REF:-archive/mac-results}"
OUT="$ROOT/paper/snapshot"
CHECK=0
[ "${1:-}" = "--check" ] && CHECK=1

cd "$ROOT"
: "${FULL_RUN:=$( [ -f results/real-labelfree/full/full_report.json ] && echo "$ROOT/results/real-labelfree/full" )}"
: "${PREMISE_RUN:=$( [ -f results/premise-switches/proofs_8plus/switches/train/switches.json ] && echo "$ROOT/results/premise-switches/proofs_8plus/switches/train" )}"
TMP="$(mktemp -d)"
[ "${KEEP_TMP:-0}" = 1 ] || trap 'rm -rf "$TMP"' EXIT
if [ "${FROM_BRANCH:-0}" = 1 ]; then
  if ! git rev-parse --verify -q "$REF" >/dev/null; then
    git fetch -q origin refs/tags/archive/mac-results:refs/tags/archive/mac-results
  fi
  SHA="$(git rev-parse --short=12 "$REF")"
  SRC="mac-results commit: $SHA"
  git archive "$REF" results | tar -x -C "$TMP"
else
  SHA="main $(git rev-parse --short=12 HEAD)"
  SRC="results: main $(git rev-parse --short=12 HEAD) (results/ plus results/pilot3 assembled from data/repro)"
  mkdir -p "$TMP/results"
  for d in results/*; do ln -s "$ROOT/$d" "$TMP/results/"; done
  mkdir -p "$TMP/results/pilot3/judge" "$TMP/results/pilot3/significance" "$TMP/results/ai_human"
  ln -s "$ROOT/data/repro/pilot_report.json" "$TMP/results/pilot3/pilot_report.json"
  ln -s "$ROOT/data/repro/pilot_msm" "$TMP/results/pilot3/msm"
  ln -s "$ROOT/data/repro/significance.json" "$TMP/results/pilot3/significance/significance.json"
  ln -s "$ROOT/data/repro/pilot_judge_labels.parquet" "$TMP/results/pilot3/judge/labels.parquet"
  ln -s "$ROOT/data/repro/pilot_steps.parquet" "$TMP/results/pilot3/judge/sample_steps.parquet"
  ln -s "$ROOT/data/repro/projects_fig/ai_human.json" "$TMP/results/ai_human/ai_human.json"
fi
mkdir -p "$TMP/switches" "$TMP/paper"
cp data/repro/switches_a.json "$TMP/switches/switches.json"
cp -R paper/. "$TMP/paper/"
rm -rf "$TMP/paper/snapshot" "$TMP/paper/figures/results_macros.tex" "$TMP/paper/figures"/table_*.tex

ARGS=(--results "$TMP/results" --paper "$TMP/paper" --switches "$TMP/switches"
      --accuracy "$ROOT/results/gold_by_source/judge_accuracy" --msm "$TMP/results/pilot3/msm")
# Gold accuracy comes from the corrected gold set in this repository (results/gold_by_source); the
# state model is the 200-state pilot fit that the figures and the text describe.
MISSING=()
if [ -n "${FULL_RUN:-}" ]; then ARGS+=(--full "$FULL_RUN"); else MISSING+=(FULL_RUN); fi
if [ -n "${PREMISE_RUN:-}" ]; then ARGS+=(--premise "$PREMISE_RUN"); else MISSING+=(PREMISE_RUN); fi
if [ ${#MISSING[@]} -gt 0 ] && [ "${ALLOW_MISSING:-0}" != 1 ]; then
  echo "missing ${MISSING[*]}: the model and premise-switch numbers would print as red dashes." >&2
  echo "Set them (see the header of this script), or ALLOW_MISSING=1 to write anyway." >&2
  exit 2
fi

python -m markov_lean.paper "${ARGS[@]}" > "$TMP/paper.log"

# Comments in the generated files name their inputs; keep the names, drop machine paths.
sanitize() {
  local f="$1"
  local label="results/"
  [ "${FROM_BRANCH:-0}" = 1 ] && label="mac-results:results/"
  python3 - "$f" "$TMP/results/" "${FULL_RUN:-/nonexistent-full}" "${PREMISE_RUN:-/nonexistent-premise}" \
      "$TMP/switches" "$ROOT/" "$label" <<'EOF'
import sys
path, res, full, prem, sw, root, label = sys.argv[1:]
t = open(path, encoding="utf-8").read()
if not label.startswith("mac-results"):  # inputs inside the repo: keep their repo paths
    full, prem = full if not full.startswith(root) else "/nonexistent-full", \
        prem if not prem.startswith(root) else "/nonexistent-premise"
for old, new in ((res, label), (full.rstrip("/"), "<full LeanDojo fit, not in the repo>"),
                 (prem.rstrip("/"), "<premise switch run, not in the repo>"),
                 (sw + "/switches.json", "data/repro/switches_a.json"), (sw, "data/repro/switches_a.json"),
                 (root, "")):
    t = t.replace(old, new)
t = "\n".join(l for l in t.splitlines() if not l.startswith("% Generated by `markov-lean paper` on")) + "\n"
open(path, "w", encoding="utf-8").write(t)
EOF
}

STAGE="$TMP/stage"
mkdir -p "$STAGE"
cp "$TMP/paper/figures/results_macros.tex" "$STAGE/"
for t in "$TMP/paper/figures"/table_*.tex; do cp "$t" "$STAGE/"; done
# Figures the text includes that are not committed under paper/figures/.
for f in "$TMP/paper/figures"/*.pdf; do
  b="$(basename "$f")"
  git ls-files --error-unmatch "paper/figures/$b" >/dev/null 2>&1 || cp "$f" "$STAGE/"
done
for f in "$STAGE"/*.tex; do sanitize "$f"; done
{
  echo "$SRC"
  echo "state model: results/pilot3/msm (= data/repro/pilot_msm), msm_report.json sha256 $(sha256sum "$TMP/results/pilot3/msm/msm_report.json" | cut -c1-16)"
  echo "gold accuracy: results/gold_by_source/judge_accuracy, judge_accuracy.json sha256 $(sha256sum results/gold_by_source/judge_accuracy/judge_accuracy.json | cut -c1-16)"
  echo "switch run: data/repro/switches_a.json sha256 $(sha256sum data/repro/switches_a.json | cut -c1-16)"
  if [ -n "${FULL_RUN:-}" ]; then
    echo "full fit: full_report.json sha256 $(sha256sum "$FULL_RUN/full_report.json" | cut -c1-16)"
  else echo "full fit: not given (its macros are red dashes)"; fi
  if [ -n "${PREMISE_RUN:-}" ]; then
    echo "premise run: switches.json sha256 $(sha256sum "$PREMISE_RUN/switches.json" | cut -c1-16)"
  else echo "premise run: not given (its macros are red dashes)"; fi
  echo "red dashes in results_macros.tex: $(grep -c '{\\tbd}' "$STAGE/results_macros.tex" || true) of $(grep -c '^\\newcommand' "$STAGE/results_macros.tex") macros (only the names the text uses reach the PDF)"
} > "$STAGE/SOURCES.txt"

if [ "$CHECK" = 1 ]; then
  # compare what the PDF prints: the .tex bodies without their % comments (the comments name the input paths,
  # which differ between FROM_BRANCH=1 and main); SOURCES.txt is shown, not compared
  status=0
  nocomment() { sed -e 's/\([^\\]\)%.*$/\1/' -e 's/^%.*$//' -e 's/[[:space:]]*$//' "$1"; }
  for f in "$STAGE"/*.tex; do
    b="$(basename "$f")"
    if [ ! -f "$OUT/$b" ] || ! cmp -s <(nocomment "$f") <(nocomment "$OUT/$b"); then
      echo "differs: paper/snapshot/$b"; status=1
    fi
  done
  diff "$OUT/SOURCES.txt" "$STAGE/SOURCES.txt" >/dev/null || { echo "inputs now (paper/snapshot/SOURCES.txt records the earlier ones):"; cat "$STAGE/SOURCES.txt"; }
  [ "$status" = 0 ] && echo "paper/snapshot/ matches its inputs ($SHA)"
  exit "$status"
fi

mkdir -p "$OUT"
find "$OUT" -maxdepth 1 -type f \( -name '*.tex' -o -name '*.pdf' -o -name 'SOURCES.txt' \) -delete
cp "$STAGE"/* "$OUT/"
echo "wrote paper/snapshot/ from $SHA ($(ls "$STAGE" | wc -l | tr -d ' ') files); rebuild with make -C paper"
