#!/usr/bin/env bash
# Wait until a workflow of this repository has had no queued or running run for 10 minutes in a row.
# Used by extra-cases.yml so two jobs on the same free NVIDIA key do not share its rate limit.
# The workflow file comes from $WAIT_FOR (dispatch input) or wait_for_workflow in
# configs/extra_cases_run.yaml (push runs); empty = no wait. Writes idle=true|false to $GITHUB_OUTPUT.
# Usage: bash scripts/wait_for_idle.sh LIMIT_MINUTES
set -euo pipefail
limit=${1:-340}
wf=${WAIT_FOR:-}
if [ -z "$wf" ] && [ -f configs/extra_cases_run.yaml ]; then
  wf=$(python3 -c 'import yaml; print((yaml.safe_load(open("configs/extra_cases_run.yaml")) or {}).get("wait_for_workflow") or "")')
fi
out=${GITHUB_OUTPUT:-/dev/stdout}
if [ -z "$wf" ]; then echo "no workflow to wait for"; echo "idle=true" >> "$out"; exit 0; fi
[[ "$wf" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "::error ::bad workflow name $wf"; exit 1; }
repo=${GITHUB_REPOSITORY:?}
quiet=0; start=$(date +%s)
while :; do
  n=0
  for st in queued in_progress waiting pending requested; do
    k=$(gh api "repos/$repo/actions/workflows/$wf/runs?status=$st&per_page=1" --jq '.total_count' 2>/dev/null || echo 1)
    n=$((n + k))
  done
  if [ "$n" = 0 ]; then quiet=$((quiet + 1)); else quiet=0; fi
  echo "$(date -u +%H:%M) $wf busy runs: $n, quiet checks: $quiet"
  if [ "$quiet" -ge 10 ]; then echo "idle=true" >> "$out"; exit 0; fi
  if [ $(( ($(date +%s) - start) / 60 )) -ge "$limit" ]; then echo "idle=false" >> "$out"; exit 0; fi
  sleep 60
done
