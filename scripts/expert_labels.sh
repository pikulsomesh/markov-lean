#!/usr/bin/env bash
# Expert step labels (src/markov_lean/expert_labels.py, docs/calibration.md): label the 303 sampled proof steps
# by area in a page on this Mac, then push the answers to the expert-labels branch.
#
#   scripts/expert_labels.sh            # open the labelling page (http://127.0.0.1:8765); Ctrl-C stops it
#   scripts/expert_labels.sh status     # how many are done
#   scripts/expert_labels.sh push       # push data/expert/labels.csv to the expert-labels branch
#
# Every answer is saved at once to data/expert/labels.csv, so you can stop and come back any time. The page
# runs only on this Mac, sends nothing anywhere and uses no API.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PY:-.venv/bin/python}"
[ -x "$PY" ] || { echo "no $PY: run scripts/setup_mac.sh first" >&2; exit 1; }
nokeys=(env -u ANTHROPIC_API_KEY -u NVIDIA_API_KEY)
case "${1:-label}" in
  label|serve) "${nokeys[@]}" "$PY" -m markov_lean.expert_labels serve ;;
  status) "${nokeys[@]}" "$PY" -m markov_lean.expert_labels status ;;
  push)
    "${nokeys[@]}" "$PY" -m markov_lean.expert_labels status
    bash scripts/push_branch.sh expert-labels data/expert/labels.csv ;;
  *) echo "usage: $0 [label|status|push]" >&2; exit 2 ;;
esac
