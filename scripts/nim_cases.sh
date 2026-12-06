#!/usr/bin/env bash
# The free NIM judge on the AI-vs-human exact cases (results/review3/ai_vs_human/REPORT.md, part d;
# docs/thursday.md, step 1c): one pinned NIM model labels a de-nested stratified sample of about 20,000
# steps of the AI-written Navier-Stokes + Euler extractions AND a sample of the same size from the human
# exact cases on disk (Carleson, PNT+, sphere packing, PFR; missing ones are skipped with a message), then
# `ai_cases run --denest --rho` puts judge labels on both sides and writes REPORT.md.
# NVIDIA's API is free (cost $0); the requests carry public Lean proofs only.
#
#   NIM_MODEL=<id> scripts/nim_cases.sh            # estimate (default): steps tables, requests, minutes; no key, no network
#   NIM_MODEL=<id> scripts/nim_cases.sh submit     # label the AI sample, then the human one (resumable), under the guard
#   NIM_MODEL=<id> scripts/nim_cases.sh collect    # rewrite each labels.parquet (ai, human, mixed) from progress.jsonl; no network
#   NIM_MODEL=<id> scripts/nim_cases.sh report     # ai_cases run --judge ... --denest --rho -> REPORT.md (guarded)
#   NIM_MODEL=<id> scripts/nim_cases.sh run        # submit, then report once both samples are answered
#   NIM_MODEL=<id> scripts/nim_cases.sh --status   # local state; no key, no network
#
# The mixed-authorship group (configs/ai_human.yaml `mixed`: the Riemann hypothesis edition, written with Claude
# and rewritten by hand) has its own sample and modes, so it never touches the AI and human samples, their
# reports or the venue call's inputs (analysis/, work/). Run them once a model's AI and human labels are in:
#   NIM_MODEL=<id> scripts/nim_cases.sh mixed-estimate   # the mixed sample's requests and minutes; offline
#   NIM_MODEL=<id> scripts/nim_cases.sh mixed            # label the mixed sample (up to PASSES passes, each
#        retrying server errors), then ai_cases run on AI + human + mixed cases -> analysis_mixed/REPORT.md
#        (switch rate, shuffle ratio per case; mixed - human and mixed - AI tests), work in work_mixed/
#   NIM_MODEL=<id> scripts/nim_cases.sh mixed-report     # only the report step of `mixed`
#
# Nested-block parents (the extractor records `have h : T := by simp [foo]` and then `simp [foo]`) are
# flagged in the steps tables (`ai_cases steps`, column nested_parent) and skipped by `nim-judge` by
# default, so no request is spent on them. submit and report run under the memory guard with its shared
# lock, the way scripts/thursday.sh does: they wait for the queue stage that is running now and never run
# next to it; a runner job or memory trouble stops them and they resume. submit needs well under 1 GB
# (it only waits on the network), so NOW=1 runs it at once instead; NOW=1 also runs report at once.
#
# Settings (environment): NIM_MODEL (required except for estimate), AI_CASES ("navier_stokes euler", from
# results/cases/<case>/csv), HUMAN_CASES ("carleson pnt sphere_packing pfr", case_study convert folders
# results/cases/<case>), SAMPLE_STEPS (20000, per side), PROMPT (v1), RPM (35), WORKERS (8; requests in flight,
# raise it when each request is slow: the RPM limiter still caps the rate), SIDES ("ai human"; the order the
# samples are labelled), TIMEOUT (300 s per request), SEED (0),
# MIXED_CASES ("rh", from results/cases/<case>/csv; sample in STEPS_DIR/mixed_steps.parquet, labels in OUT/mixed),
# PASSES (3, label passes of `mixed`), STEPS_DIR (data/cases/nim), OUT (results/ai_vs_human_nim/<model>), PROXY (results/cases/source, used
# when present), N_PERM (1000), N_BOOT (2000), RHO_BOOT (1000), FRESH_STEPS=1 rebuilds the steps tables,
# HOURS (guard limit, 72), MIN_FREE_GB (1), RESUME_FREE_GB (3), GUARD_LOCK, YIELD_TO_RUNNER=0 (for tests
# run inside a runner job), STATE=<OUT>/guard.json, CASES_ROOT (results/cases), PY.
# submit needs NVIDIA_API_KEY in the environment; the script never prints it, and every other stage runs
# with it (and ANTHROPIC_API_KEY) removed from the environment.
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PY:-.venv/bin/python}"
AI_CASES="${AI_CASES:-navier_stokes euler}"
HUMAN_CASES="${HUMAN_CASES:-carleson pnt sphere_packing pfr}"
SAMPLE_STEPS="${SAMPLE_STEPS:-20000}"
PROMPT="${PROMPT:-v1}"
RPM="${RPM:-35}"
WORKERS="${WORKERS:-8}"
SIDES="${SIDES:-ai human}"     # label order; "human ai" gets the case-judge test's labels first
TIMEOUT="${TIMEOUT:-300}"     # seconds per request before it counts as a server error and is retried
SEED="${SEED:-0}"
STEPS_DIR="${STEPS_DIR:-data/cases/nim}"
PROXY="${PROXY:-results/cases/source}"
CASES_ROOT="${CASES_ROOT:-results/cases}"
MIXED_CASES="${MIXED_CASES:-rh}"
PASSES="${PASSES:-3}"
[ -x "$PY" ] || command -v "$PY" >/dev/null || { echo "no $PY: run scripts/setup_mac.sh first" >&2; exit 1; }

mode="${1:-estimate}"
[ $# -gt 0 ] && shift
say() { printf '[nim cases %s] %s\n' "$(date '+%H:%M')" "$*"; }
need_model() {
  [ -n "${NIM_MODEL:-}" ] || { echo "set NIM_MODEL to the model id (markov-lean nim-judge models)" >&2; exit 1; }
}
need_key() {
  [ -n "${NVIDIA_API_KEY:-}" ] || { echo "NVIDIA_API_KEY is not set in this shell; nothing sent" >&2; exit 1; }
}
nokeys=(env -u ANTHROPIC_API_KEY -u NVIDIA_API_KEY)
if [ -n "${NIM_MODEL:-}" ]; then
  OUT="${OUT:-results/ai_vs_human_nim/$("$PY" -c 'import sys; from markov_lean.nim_judge import slug; print(slug(sys.argv[1]))' "$NIM_MODEL")$( [ "$PROMPT" = v1 ] || echo "_$PROMPT" )}"
  STATE="${STATE:-$OUT/guard.json}"
fi
AI_STEPS="$STEPS_DIR/ai_steps.parquet"
HUMAN_STEPS="$STEPS_DIR/human_steps.parquet"
MIXED_STEPS="$STEPS_DIR/mixed_steps.parquet"

ai_dirs() {
  for c in $AI_CASES; do
    d=$CASES_ROOT/$c/csv
    if [ -f "$d/steps_compact.csv" ]; then echo "$d"; else echo "AI case $c: no $d/steps_compact.csv; skipped" >&2; fi
  done
}
mixed_dirs() {
  for c in $MIXED_CASES; do
    d=$CASES_ROOT/$c/csv
    if [ -f "$d/steps_compact.csv" ]; then echo "$d"; else echo "mixed case $c: no $d/steps_compact.csv; skipped" >&2; fi
  done
}
human_dirs() {   # case_study convert folders with steps and free labels; the others are named and skipped
  for c in $HUMAN_CASES; do
    d=$CASES_ROOT/$c
    if [ -f "$d/steps.parquet" ] && [ -f "$d/free_labels.parquet" ] && [ -f "$d/premises.parquet" ]; then echo "$d"
    else echo "human case $c: no $d/steps.parquet + free_labels.parquet (scripts/case_extract.sh); skipped" >&2; fi
  done
}

prepare() {   # the two steps tables (goal states, nested_parent flag); local, no key
  mkdir -p "$STEPS_DIR"
  local a h
  a=$(ai_dirs | tr '\n' ' '); h=$(human_dirs | tr '\n' ' ')
  [ -n "$a" ] || { echo "no AI case export under $CASES_ROOT/{${AI_CASES// /,}}/csv" >&2; exit 1; }
  if [ "${FRESH_STEPS:-0}" = 1 ] || [ ! -f "$AI_STEPS" ]; then
    # shellcheck disable=SC2046
    "${nokeys[@]}" "$PY" -m markov_lean.ai_cases steps $(for d in $a; do echo --case "$d"; done) --out "$AI_STEPS"
  fi
  if [ -z "$h" ]; then
    echo "no human exact case on disk; only the AI side can be labelled" >&2
  elif [ "${FRESH_STEPS:-0}" = 1 ] || [ ! -f "$HUMAN_STEPS" ]; then
    # shellcheck disable=SC2046
    "${nokeys[@]}" "$PY" -m markov_lean.ai_cases steps $(for d in $h; do echo --case "$d"; done) --out "$HUMAN_STEPS"
  fi
}

prepare_mixed() {   # the mixed cases' steps table, sampled on its own; local, no key
  mkdir -p "$STEPS_DIR"
  local m
  m=$(mixed_dirs | tr '\n' ' ')
  [ -n "$m" ] || { echo "no mixed case export under $CASES_ROOT/{${MIXED_CASES// /,}}/csv" >&2; exit 1; }
  if [ "${FRESH_STEPS:-0}" = 1 ] || [ ! -f "$MIXED_STEPS" ]; then
    # shellcheck disable=SC2046
    "${nokeys[@]}" "$PY" -m markov_lean.ai_cases steps $(for d in $m; do echo --case "$d"; done) --out "$MIXED_STEPS"
  fi
}

side_args() {   # $1 = ai|human|mixed
  local s=$AI_STEPS; [ "$1" = human ] && s=$HUMAN_STEPS; [ "$1" = mixed ] && s=$MIXED_STEPS
  echo --steps "$s" --stratify-by source --sample-steps "$SAMPLE_STEPS" --prompt "$PROMPT" --seed "$SEED"
}

estimate() {   # one line per side: requests, minutes at RPM and at 40/min
  prepare
  for side in ai human; do
    [ "$side" = human ] && [ ! -f "$HUMAN_STEPS" ] && continue
    printf '%s: ' "$side"   # nim-judge prints any skipped-parent note first
    # shellcheck disable=SC2046
    "${nokeys[@]}" "$PY" -m markov_lean.nim_judge estimate $(side_args $side) --rpm "$RPM" "$@"
  done
}

label() {   # run by the guard (or at once with NOW=1); the key stays in this environment only
  for side in $SIDES; do
    [ "$side" = human ] && [ ! -f "$HUMAN_STEPS" ] && { say "no human steps table; human side skipped"; continue; }
    [ "$side" = mixed ] && [ ! -f "$MIXED_STEPS" ] && { say "no mixed steps table; mixed side skipped"; continue; }
    say "$side: labelling with $NIM_MODEL -> $OUT/$side"
    # shellcheck disable=SC2046
    "$PY" -m markov_lean.nim_judge label $(side_args $side) --model "$NIM_MODEL" --rpm "$RPM" \
      --workers "$WORKERS" --timeout "$TIMEOUT" --out "$OUT/$side" "$@" || say "$side: label stopped (rerun submit to resume)"
  done
}

complete() {
  local ok=0
  "${nokeys[@]}" "$PY" -m markov_lean.nim_judge status --out "$OUT/ai" --check || ok=1
  if [ -f "$HUMAN_STEPS" ]; then "${nokeys[@]}" "$PY" -m markov_lean.nim_judge status --out "$OUT/human" --check || ok=1; fi
  return $ok
}

guarded() {   # the memory guard exactly as scripts/thursday.sh calls it
  env -u ANTHROPIC_API_KEY PYTHONUNBUFFERED=1 "$PY" -m markov_lean.mac_guard --hours "${HOURS:-72}" \
    --state "$STATE" --min-free-gb "${MIN_FREE_GB:-1}" --resume-free-gb "${RESUME_FREE_GB:-3}" \
    ${GUARD_LOCK+--lock "$GUARD_LOCK"} $( [ "${YIELD_TO_RUNNER:-1}" = 0 ] && echo --no-runner-yield ) \
    -- "$@"
}

submit() {
  need_model; need_key
  mkdir -p "$OUT"
  echo "Will send (nothing yet): one request per proof to NVIDIA's API (free), model $NIM_MODEL, prompt $PROMPT,"
  echo "each holding one public Lean proof (its tactics and goal states, nested-block parents left out):"
  estimate
  echo "Output: $OUT/ai and $OUT/human (judge nim/$NIM_MODEL)"
  if [ "${NOW:-0}" = 1 ]; then
    env -u ANTHROPIC_API_KEY PYTHONUNBUFFERED=1 bash "$0" --label "$@" || true
  else
    echo "waiting for the memory guard's lock (the running queue stage finishes first); NOW=1 skips the wait"
    guarded bash "$0" --label "$@" || true
  fi
  if ! complete; then
    echo "labelling is not finished (time limit or repeated failures); run submit again to resume"
    return 1
  fi
}

judge_name() { "$PY" -c 'import sys; from markov_lean.nim_judge import judge_name; print(judge_name(sys.argv[1], sys.argv[2]))' "$NIM_MODEL" "$PROMPT"; }
report_cmd() {   # sets RCMD: ai_cases run on every case on disk, judge labels from both sides
  # (with $1 = mixed: the mixed cases and labels too, into work_mixed/ and analysis_mixed/)
  local d work=work analysis=analysis
  RCMD=("$PY" -m markov_lean.ai_cases run)
  for d in $(ai_dirs) $(human_dirs 2>/dev/null); do RCMD+=(--case "$d"); done
  RCMD+=(--judge "$OUT/ai/labels.parquet")
  [ -f "$OUT/human/labels.parquet" ] && RCMD+=(--judge "$OUT/human/labels.parquet")
  if [ "${1:-}" = mixed ]; then
    for d in $(mixed_dirs); do RCMD+=(--case "$d"); done
    RCMD+=(--judge "$OUT/mixed/labels.parquet")
    work=work_mixed; analysis=analysis_mixed
  fi
  [ -f "$PROXY/summary.json" ] && RCMD+=(--human "$PROXY")
  RCMD+=(--judge-name "$(judge_name)" --work "$OUT/$work" --out "$OUT/$analysis" --denest --rho
         --n-perm "${N_PERM:-1000}" --n-boot "${N_BOOT:-2000}" --rho-boot "${RHO_BOOT:-1000}")
}

report() {
  need_model
  [ -f "$OUT/ai/labels.parquet" ] || { echo "no labels in $OUT/ai; run submit first" >&2; exit 1; }
  [ -f "$OUT/human/labels.parquet" ] || say "no human labels yet: the report will have judge rows for the AI side only"
  mkdir -p "$OUT"
  rm -f "$OUT/report.done"
  if [ "${NOW:-0}" = 1 ]; then
    "${nokeys[@]}" bash "$0" --report
  else
    say "waiting for the memory guard's lock (the running queue stage finishes first); NOW=1 skips the wait"
    guarded "${nokeys[@]}" bash "$0" --report
  fi
  [ -f "$OUT/report.done" ] || { say "stopped before the end (guard limit HOURS=${HOURS:-72}); rerun report"; return 1; }
  say "done. Send Claude: $OUT/analysis/REPORT.md"
}

mixed_estimate() {
  prepare_mixed
  printf 'mixed: '
  # shellcheck disable=SC2046
  "${nokeys[@]}" "$PY" -m markov_lean.nim_judge estimate $(side_args mixed) --rpm "$RPM" "$@"
}

mixed_submit() {   # label the mixed sample in up to PASSES passes (each retries server errors)
  need_model; need_key
  mkdir -p "$OUT"
  STATE="${STATE_MIXED:-$OUT/guard_mixed.json}"
  echo "Will send (nothing yet): one request per proof to NVIDIA's API (free), model $NIM_MODEL, prompt $PROMPT,"
  echo "each holding one public Lean proof (its tactics and goal states, nested-block parents left out):"
  mixed_estimate
  echo "Output: $OUT/mixed (judge nim/$NIM_MODEL)"
  local pass
  for pass in $(seq 1 "$PASSES"); do
    say "mixed: label pass $pass of $PASSES"
    if [ "${NOW:-0}" = 1 ]; then
      env -u ANTHROPIC_API_KEY PYTHONUNBUFFERED=1 SIDES=mixed bash "$0" --label "$@" || true
    else
      guarded env SIDES=mixed bash "$0" --label "$@" || true
    fi
    "${nokeys[@]}" "$PY" -m markov_lean.nim_judge status --out "$OUT/mixed" --check && return 0
  done
  say "mixed: some proofs still have no final answer after $PASSES passes; the report uses the labels that are in"
  return 0
}

mixed_report() {
  need_model
  local s
  for s in ai human mixed; do
    [ -f "$OUT/$s/labels.parquet" ] || { echo "no labels in $OUT/$s: the mixed report needs this model's AI and human case labels (submit) and the mixed ones (mixed)" >&2; return 1; }
  done
  STATE="${STATE_MIXED:-$OUT/guard_mixed.json}"
  rm -f "$OUT/report_mixed.done"
  if [ "${NOW:-0}" = 1 ]; then
    "${nokeys[@]}" bash "$0" --report-mixed
  else
    say "waiting for the memory guard's lock (the running queue stage finishes first); NOW=1 skips the wait"
    guarded "${nokeys[@]}" bash "$0" --report-mixed
  fi
  [ -f "$OUT/report_mixed.done" ] || { say "stopped before the end (guard limit HOURS=${HOURS:-72}); rerun mixed-report"; return 1; }
  say "done. Send Claude: $OUT/analysis_mixed/REPORT.md"
}

case "$mode" in
  estimate) estimate "$@" ;;
  submit|label) submit "$@" ;;
  --label) need_model; need_key; label "$@" ;;
  --report)
    need_model; report_cmd
    "${RCMD[@]}"
    date '+%Y-%m-%d %H:%M' > "$OUT/report.done" ;;
  collect|export)
    need_model
    for side in ai human mixed; do
      [ -f "$OUT/$side/progress.jsonl" ] || continue
      "${nokeys[@]}" "$PY" -m markov_lean.nim_judge export --out "$OUT/$side"
      "${nokeys[@]}" "$PY" -m markov_lean.nim_judge status --out "$OUT/$side"
    done ;;
  report|compare) report ;;
  run) submit && report ;;
  mixed-estimate) mixed_estimate "$@" ;;
  mixed) mixed_submit "$@" && mixed_report ;;
  mixed-report) mixed_report ;;
  --report-mixed)
    need_model; report_cmd mixed
    "${RCMD[@]}"
    date '+%Y-%m-%d %H:%M' > "$OUT/report_mixed.done" ;;
  --dry-run-mixed) need_model; report_cmd mixed; echo "${RCMD[*]}" ;;
  --status|status)
    need_model
    for side in ai human; do "${nokeys[@]}" "$PY" -m markov_lean.nim_judge status --out "$OUT/$side"; done
    [ -d "$OUT/mixed" ] && "${nokeys[@]}" "$PY" -m markov_lean.nim_judge status --out "$OUT/mixed"
    for side in ai human mixed; do
      if [ -f "$OUT/$side/progress.jsonl" ]; then "${nokeys[@]}" "$PY" -m markov_lean.nim_judge pace --out "$OUT/$side" --workers "$WORKERS"; fi
    done
    [ -f "$OUT/analysis/REPORT.md" ] && echo "report: $OUT/analysis/REPORT.md" || echo "report: not yet"
    [ -f "$OUT/analysis_mixed/REPORT.md" ] && echo "mixed report: $OUT/analysis_mixed/REPORT.md"
    [ -f "$STATE" ] && "$PY" -m markov_lean.mac_guard --status --state "$STATE" || true ;;
  --dry-run) need_model; report_cmd; echo "${RCMD[*]}" ;;
  *)
    echo "usage: NIM_MODEL=<id> $0 [estimate|submit|collect|report|run|mixed-estimate|mixed|mixed-report|--status|--dry-run]" >&2
    exit 2 ;;
esac
