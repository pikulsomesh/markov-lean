#!/usr/bin/env bash
# Names-hidden one goal per call against batched labels, split by Mathlib folder, home area and place in the
# proof, with switch overlap and expert agreement (src/markov_lean/names_hidden_compare.py). Free: no API call.
#
#   scripts/names_hidden_compare.sh          # labels saved so far: every output marked PARTIAL
#   FINAL=1 scripts/names_hidden_compare.sh  # once the names-hidden run is complete
#
# Reads the committed copies in data/repro (error_persistence/step_one_goal{,_bare}_{labels.parquet,sample.json,
# summary.json} and judge_families/expert/stepfun-ai_step-5-preview/labels.parquet); FROM_BRANCHES=1 reads the
# branches they were copied from instead: one-goal-bare-labels (the names-hidden run), one-goal-labels (names shown,
# 300 proofs, also the expert items) and claude/judge-families-results (Step 5 batched on the expert proofs). The headline is checked
# against calibration.py one-goal on the same labels (what scripts/ingest.sh one-goal-bare reports).
# Writes results/names_hidden_compare/ and paper/figures/names_hidden_compare.pdf. Settings: PY, BOOT, KEEP_TMP=1.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PY:-.venv/bin/python}"
[ -x "$PY" ] || PY="$(command -v python3)"
BOOT="${BOOT:-2000}"
TMP="$(mktemp -d)"
[ "${KEEP_TMP:-0}" = 1 ] || trap 'rm -rf "$TMP"' EXIT
export PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}"

fetch() {   # fetch <ref> <dest> <regex>
  local ref="$1" dest="$2" re="$3" files
  git fetch --quiet --depth 1 origin "$ref" || { echo "cannot fetch $ref" >&2; return 1; }
  mapfile -t files < <(git ls-tree -r --name-only FETCH_HEAD | grep -E "$re" || true)
  [ ${#files[@]} -gt 0 ] || { echo "$ref has no files matching $re" >&2; return 1; }
  mkdir -p "$dest"
  git archive FETCH_HEAD -- "${files[@]}" | tar -x -C "$dest"
  git rev-parse FETCH_HEAD
}

E=data/repro/error_persistence
JF=data/repro/judge_families/expert/stepfun-ai_step-5-preview/labels.parquet
if [ "${FROM_BRANCHES:-0}" != 1 ] && [ -f "$E/step_one_goal_bare_sample.json" ]; then
  # the same label tables (blobs 1376e67, c82ea23) with each run's sample.json beside them as <stem>_sample.json
  sha="dd68b38 (committed copy in $E)"
  labels="$E/step_one_goal_bare_labels.parquet"
  src="$E"
  extra=(--shown "$E/step_one_goal_labels.parquet" --context "one goal names shown#one_goal=$E/step_one_goal_labels.parquet")
  [ -f "$JF" ] && extra+=(--context "batched whole proof=$JF")
else
  if [ ! -f data/pilot3/sample_steps.parquet ] && [ ! -f results/pilot3/judge/sample_steps.parquet ]; then
    echo "== pilot steps and Claude labels from mac-results (not committed)"
    fetch mac-results . '^results/pilot3/judge/(labels|sample_steps)\.parquet$' >/dev/null
  fi

  sha="$(fetch one-goal-bare-labels "$TMP/ogb" '^results/one_goal/[^/]+_goal/(labels\.parquet|sample\.json|summary\.json)$')"
  src="$(dirname "$(ls "$TMP"/ogb/results/one_goal/*_goal/labels.parquet | head -1)")"
  extra=()
  if fetch one-goal-labels "$TMP/og" '^results/one_goal/[^/]+/(labels\.parquet|sample\.json)$' >/dev/null; then
    shown="$(ls "$TMP"/og/results/one_goal/*/labels.parquet | grep -vE '_goal/labels\.parquet$' | head -1)"
    extra+=(--shown "$shown" --context "one goal names shown#one_goal=$shown")
  fi
  if fetch claude/judge-families-results "$TMP/jf" '^results/judge_families/expert/stepfun-ai_step-5-preview/labels\.parquet$' >/dev/null; then
    extra+=(--context "batched whole proof=$TMP/jf/results/judge_families/expert/stepfun-ai_step-5-preview/labels.parquet")
  fi
  labels="$src/labels.parquet"
fi

echo "== headline as calibration.py one-goal computes it ($src, branch one-goal-bare-labels $sha)"
"$PY" -m markov_lean.calibration one-goal --labels "$labels" --out "$TMP/calib" --boot "$BOOT" >/dev/null

final=(); [ "${FINAL:-0}" = 1 ] && final=(--final)
echo "== names_hidden_compare"
"$PY" -m markov_lean.names_hidden_compare --labels "$labels" --out results/names_hidden_compare \
  --calibration-summary "$TMP/calib/summary.json" --figures paper/figures --boot "$BOOT" "${extra[@]}" "${final[@]}"
printf 'branch one-goal-bare-labels %s\n' "$sha" > results/names_hidden_compare/SOURCE.txt
