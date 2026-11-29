#!/usr/bin/env bash
# The judge-context control with the Claude API judges (src/markov_lean/claude_context_control.py,
# docs/context_control.md): the Qwen control's 300 proofs, shown to Claude Haiku 5.5 and Sonnet 5.5
# with the steps shuffled (and, with --with-ordered, also in order), through Message Batches.
# This spends money: it is not a mac_queue stage, and `submit` refuses unless you pass
# --confirm-usd with an amount at least the estimate (the $85 cap of configs/judge.yaml still applies).
#
#   scripts/claude_context_control.sh                      # estimate (default): no key, no network
#   scripts/claude_context_control.sh submit --confirm-usd 3.19                 # shuffled only
#   scripts/claude_context_control.sh submit --with-ordered --confirm-usd 6.38  # plus a fresh ordered rerun
#   scripts/claude_context_control.sh collect              # waits for the batches; rerun to resume
#   scripts/claude_context_control.sh collect --no-wait    # check once
#   scripts/claude_context_control.sh compare              # rho and content-matched ratio, REPORT.md
#   scripts/claude_context_control.sh --status             # local state; no key, no network
#
# Settings: RUN=results/pilot3, PROOFS=300, OUT=results/context_control/claude,
# STEPS=<RUN>/judge/sample_steps.parquet, LABELS=<RUN>/judge/labels.parquet. submit and collect need
# ANTHROPIC_API_KEY in the environment; the scripts never print it.
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PY:-.venv/bin/python}"
RUN="${RUN:-results/pilot3}"
PROOFS="${PROOFS:-300}"
OUT="${OUT:-results/context_control/claude}"
STEPS="${STEPS:-$RUN/judge/sample_steps.parquet}"
LABELS="${LABELS:-$RUN/judge/labels.parquet}"
[ -x "$PY" ] || { echo "no $PY: run scripts/setup_mac.sh first" >&2; exit 1; }

mode="${1:-estimate}"
[ $# -gt 0 ] && shift
data=(--steps "$STEPS" --labels "$LABELS")
need_key() { [ -n "${ANTHROPIC_API_KEY:-}" ] || { echo "ANTHROPIC_API_KEY is not set in this shell" >&2; exit 1; }; }

case "$mode" in
  estimate)
    env -u ANTHROPIC_API_KEY "$PY" -m markov_lean.claude_context_control estimate "${data[@]}" --proofs "$PROOFS" "$@" ;;
  submit)
    need_key
    "$PY" -m markov_lean.claude_context_control submit "${data[@]}" --proofs "$PROOFS" --out "$OUT" "$@" ;;
  collect)
    need_key
    PYTHONUNBUFFERED=1 "$PY" -m markov_lean.claude_context_control collect --out "$OUT" "$@" ;;
  compare)
    env -u ANTHROPIC_API_KEY "$PY" -m markov_lean.claude_context_control compare "${data[@]}" --out "$OUT" "$@" ;;
  --status|status)
    env -u ANTHROPIC_API_KEY "$PY" -m markov_lean.claude_context_control status --out "$OUT" ;;
  *)
    echo "usage: $0 [estimate|submit --confirm-usd X [--with-ordered]|collect [--no-wait]|compare|--status]" >&2
    exit 2 ;;
esac
