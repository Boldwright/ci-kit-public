#!/usr/bin/env bash
# semgrep_packs.sh: the free Semgrep rule packs, where every finding blocks. (Boldwright/ci-kit #74)
# Run by the security check (when the packs share its job) and by the semgrep-packs check (their own job, so each scan
# has its own time limit). What the platform scan blocks is set in Semgrep's web Policies, outside the repo, and on
# 2026-10-28 it let shell=True through with "No blocking findings" (canary/shell-injection, run 40809741372). These
# packs are named in the workflow and every finding blocks, whatever the web says.
# Env: KIT, RUNNER_TEMP, GITHUB_STEP_SUMMARY, SEMGREP_CONFIGS, SEMGREP_EXCLUDE, SEMGREP_TIMEOUT,
#      SEMGREP_TIMEOUT_THRESHOLD, SEMGREP_TIMEOUT_SKIPS, and GITHUB_BASE_REF on a pull request.
set -euo pipefail
sg="$RUNNER_TEMP/semgrep/bin/semgrep"
# On a pull request, diff-aware against the merge base from the full history already checked out (as before the
# split, when the platform branch exported it into the same shell). A push or a schedule run scans everything.
if [ -n "${GITHUB_BASE_REF:-}" ]; then
  SEMGREP_BASELINE_COMMIT=$(git merge-base "origin/$GITHUB_BASE_REF" HEAD)
  export SEMGREP_BASELINE_COMMIT
fi
echo "Semgrep: free rule packs ($SEMGREP_CONFIGS), every finding blocks" >> "$GITHUB_STEP_SUMMARY"
cfg=(); for c in $SEMGREP_CONFIGS; do cfg+=(--config "$c"); done
ex=(); for e in $SEMGREP_EXCLUDE; do ex+=(--exclude "$e"); done
rc=0
"$sg" scan "${cfg[@]}" "${ex[@]}" --metrics=off --error \
  --timeout "$SEMGREP_TIMEOUT" --timeout-threshold "$SEMGREP_TIMEOUT_THRESHOLD" \
  --json-output="$RUNNER_TEMP/semgrep-packs.json" . || rc=$?
# A file Semgrep stopped scanning after rule timeouts passes --error silently: name it on the run page.
python "$KIT/scripts/semgrep_timeouts.py" "$RUNNER_TEMP/semgrep-packs.json" --label "free rule packs" \
  --threshold "$SEMGREP_TIMEOUT_THRESHOLD" --mode "$SEMGREP_TIMEOUT_SKIPS" || { [ "$rc" -ne 0 ] || rc=1; }
exit "$rc"
