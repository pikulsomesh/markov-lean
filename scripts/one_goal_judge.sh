#!/usr/bin/env bash
# One goal per call (src/markov_lean/one_goal.py, docs/calibration.md): the Step judge on NVIDIA's free API labels
# the context controls' 300 proofs whole (batched) and one goal per request, plus the 303 expert-sample steps.
# About 5,800 requests, roughly 3 hours at 35 a minute. Cost $0; only public Mathlib proofs are sent; no Anthropic key.
#
#   scripts/one_goal_judge.sh            # estimate: requests and hours; no key, no network
#   scripts/one_goal_judge.sh submit     # label (resumable); waits for any other judge run on this Mac first
#   scripts/one_goal_judge.sh status     # local state
#   scripts/one_goal_judge.sh push       # push the labels to the one-goal-labels branch
#
# submit first waits while another judge job runs on this Mac (nim_cases.sh, nim_new_judges.sh, thursday.sh,
# after_case_judges.sh or any markov_lean judge module), checking every 5 minutes, then runs under the memory
# guard's lock like the other queue stages (NOW=1 skips the lock, not the wait). Stopped runs resume.
#
# Settings: NIM_MODEL (stepfun-ai/step-5-preview), VIEW (statement; goal hides the theorem too), RPM (35),
# WORKERS (8), RUN (results/pilot3), STEPS, LABELS, OUT (results/one_goal/<model>), HOURS (72), MIN_FREE_GB (1),
# RESUME_FREE_GB (3), PY. submit needs NVIDIA_API_KEY in this shell; it is never printed.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PY:-.venv/bin/python}"
NIM_MODEL="${NIM_MODEL:-stepfun-ai/step-5-preview}"
VIEW="${VIEW:-statement}"
RPM="${RPM:-35}"
WORKERS="${WORKERS:-8}"
RUN="${RUN:-results/pilot3}"
[ -x "$PY" ] || { echo "no $PY: run scripts/setup_mac.sh first" >&2; exit 1; }
OUT="${OUT:-$("$PY" -c 'import sys; from markov_lean.one_goal import default_out; print(default_out(sys.argv[1], sys.argv[2]))' "$NIM_MODEL" "$VIEW")}"
STATE="${STATE:-$OUT/guard.json}"
nokeys=(env -u ANTHROPIC_API_KEY -u NVIDIA_API_KEY)
data=(--run "$RUN" ${STEPS:+--steps "$STEPS"} ${LABELS:+--labels "$LABELS"})
args=(--model "$NIM_MODEL" --view "$VIEW" --rpm "$RPM" --workers "$WORKERS" --out "$OUT")
OTHERS='scripts/(nim_cases|nim_new_judges|thursday|after_case_judges|after_judges|nim_context_control|claude_context_control)\.sh|markov_lean\.(nim_judge|ai_cases|three_judges|nim_context_control|claude_context_control|ollama_judge|context_control)'

wait_for_others() {
  local first=1
  while pids="$(pgrep -f "$OTHERS" | grep -v -x -e "$$" -e "$PPID" || true)"; [ -n "$pids" ]; do
    if [ "$first" = 1 ]; then
      echo "another judge job is running on this Mac; waiting for it to finish before sending anything:"
      ps -o pid=,etime=,command= -p $(echo $pids | tr ' ' ',') | cut -c1-150 || true
      first=0
    fi
    sleep 300
  done
}

case "${1:-estimate}" in
  estimate) "${nokeys[@]}" "$PY" -m markov_lean.one_goal estimate "${data[@]}" "${args[@]}" ;;
  submit|label)
    [ -n "${NVIDIA_API_KEY:-}" ] || { echo "NVIDIA_API_KEY is not set in this shell; nothing sent" >&2; exit 1; }
    mkdir -p "$OUT"
    wait_for_others
    echo "Will send (nothing yet):"
    "${nokeys[@]}" "$PY" -m markov_lean.one_goal estimate "${data[@]}" "${args[@]}"
    label=("$PY" -m markov_lean.one_goal label "${data[@]}" "${args[@]}")
    if [ "${NOW:-0}" = 1 ]; then
      env -u ANTHROPIC_API_KEY PYTHONUNBUFFERED=1 "${label[@]}" || true
    else
      echo "waiting for the memory guard's lock (a running queue stage finishes first); NOW=1 skips the lock"
      env -u ANTHROPIC_API_KEY PYTHONUNBUFFERED=1 "$PY" -m markov_lean.mac_guard --hours "${HOURS:-72}" \
        --state "$STATE" --min-free-gb "${MIN_FREE_GB:-1}" --resume-free-gb "${RESUME_FREE_GB:-3}" \
        ${GUARD_LOCK+--lock "$GUARD_LOCK"} $( [ "${YIELD_TO_RUNNER:-1}" = 0 ] && echo --no-runner-yield ) \
        -- "${label[@]}" || true
    fi
    "${nokeys[@]}" "$PY" -m markov_lean.one_goal status --out "$OUT" --check || {
      echo "not finished (time limit or repeated server errors); run submit again to resume"; exit 1; } ;;
  status|--status)
    "${nokeys[@]}" "$PY" -m markov_lean.one_goal status --out "$OUT"
    [ -f "$STATE" ] && "$PY" -m markov_lean.mac_guard --status --state "$STATE" || true ;;
  collect|export) "${nokeys[@]}" "$PY" -m markov_lean.one_goal export --out "$OUT" ;;
  push)
    "${nokeys[@]}" "$PY" -m markov_lean.one_goal export --out "$OUT"
    files=()
    for f in labels.parquet progress.jsonl sample.json summary.json nim_stats.json; do
      [ -f "$OUT/$f" ] && files+=("$OUT/$f")
    done
    bash scripts/push_branch.sh one-goal-labels "${files[@]}" ;;
  *) echo "usage: $0 [estimate|submit|status|collect|push]" >&2; exit 2 ;;
esac
