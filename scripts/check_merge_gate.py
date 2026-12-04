"""check_merge_gate: the one required check is green only when the fixed set of checks all ran and passed.
(ci-kit, 2026-10-28)

Why: each repo used to write its own merge-gate job with its own `needs:` list, and the job only
judged the jobs in that list. A repo could drop a check from `needs` and still go green. This check
takes the results of every job in `needs` and fails unless:

  * every one of REQUIRED (the shared ci-kit checks) is there and passed, and
  * at least one other job (the repo's own tests) is there and passed, and
  * no job in `needs` failed, was skipped or was cancelled, and
  * the merge-gate job itself has `if: always()` (or `!cancelled()`), so a failed test job cannot
    make GitHub skip it: a skipped required check counts as passed (Research Gate 66400, 66425).

One exception, decided by the event GitHub reports and never by the repo (2026-10-31, Boldwright/ci-kit #10, as in
client-a/ci-kit-fork): `performance` compares a pull request with its base, so on a push or a schedule run (no
base) its skipped job is allowed and shown as ➖, never ✅ (nothing ran) and never ❌ (nothing failed).

    RESULTS='${{ toJSON(needs) }}' python check_merge_gate.py      # in the repo's merge-gate job
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import sys

REQUIRED = ("descriptions", "otel-contract", "security", "pr-summary")
# Process checks, ported from client-a/ci-kit-fork (2026-10-31): fix-proof (ci-kit-fork #22), socket (#25) and
# skips (Boldwright/ci-kit #11). fix-proof and socket pass by themselves on a push or schedule (no pull request to
# check), so a repo runs them on every event and none is ever skipped. issue-research runs on issue events, outside
# any merge-gate, so it is not here.
REQUIRED += ("fix-proof", "socket", "skips")

# ── performance (2026-10-31, Boldwright/ci-kit #10; ported from client-a/ci-kit-fork 5864225) ──────────────────
# Every repo runs the performance check, so it is required. It needs a pull request's base, so on any other event its
# job is skipped by design and that skip alone is allowed. The event is GITHUB_EVENT_NAME, set by GitHub; without one
# the skip fails closed.
REQUIRED = (*REQUIRED, "performance")
PR_ONLY = ("performance",)
MARK = {"pass": "✅", "allowed": "➖", "fail": "❌"}


def outcome(name: str, v, event: str = "pull_request") -> str:
    """'pass', 'allowed' (a pull-request-only check skipped on another event) or 'fail'. The verdict and the table
    both read this, so they cannot disagree (Client A's table once marked the allowed push skip ❌ next to a green verdict)."""
    result = (v or {}).get("result")
    if result == "skipped" and name in PR_ONLY and event != "pull_request":
        return "allowed"
    return "pass" if result == "success" else "fail"

# n8n-expressions (2026-10-31, ci-kit #16): every repo runs it; a repo with no n8n workflow exports passes with a note,
# so requiring it costs such a repo one job and stops a repo with exports from dropping it.
REQUIRED = (*REQUIRED, "n8n-expressions")

# A merge-gate job runs only when its needs succeed unless its `if:` says otherwise. When a test job fails,
# GitHub then SKIPS merge-gate, and a skipped required check counts as passed (GitHub Docs, Troubleshooting
# required status checks; Research Gate 66400, 66425). So the job must run whatever its needs did.
RUNS_AFTER_FAILURE = re.compile(r"\balways\(\)|!\s*cancelled\(\)")


def job_if(workflow_text: str, job: str) -> str | None:
    """The `if:` of `job` in a workflow file, '' when it has none, None when the job is not found."""
    lines = workflow_text.splitlines()
    try:
        start = next(i for i, l in enumerate(lines) if re.match(r"^jobs:\s*(#.*)?$", l))
    except StopIteration:
        return None
    head = re.compile(r"^(\s+)" + re.escape(job) + r":\s*(#.*)?$")
    for i in range(start + 1, len(lines)):
        m = head.match(lines[i])
        if not m:
            continue
        indent = len(m.group(1))
        for l in lines[i + 1:]:
            if l.strip() and not l.lstrip().startswith("#") and len(l) - len(l.lstrip()) <= indent:
                break
            k = re.match(r"^\s+if:\s*(.*)$", l)
            if k and len(l) - len(l.lstrip()) == indent + 2:
                return k.group(1).strip()
        return ""
    return None


def gate_job_problem(workflow_text: str, job: str) -> list[str]:
    cond = job_if(workflow_text, job)
    if cond is None:
        return [f"could not find job `{job}` in this workflow to check its `if:`"]
    if not RUNS_AFTER_FAILURE.search(cond):
        return [f"`{job}` needs `if: always()` (or `!cancelled()`): without it a failed test job makes GitHub skip "
                f"merge-gate, and a skipped required check counts as passed"]
    return []


def problems(results: dict, required=REQUIRED, event: str = "pull_request") -> list[str]:
    out = []
    for name in required:
        if name not in results:
            out.append(f"`{name}` is not in this merge-gate's needs: every Boldwright repo runs it, so it cannot be left out")
    for name, v in results.items():
        if outcome(name, v, event) == "allowed":
            continue
        if (v or {}).get("result") != "success":
            out.append(f"`{name}` did not pass ({(v or {}).get('result', 'no result')})")
    if not [n for n in results if n not in required]:
        out.append("no job of this repo's own (its tests) is in needs: the shared checks alone do not prove the change works")
    return out


def main() -> int:
    results = json.loads(os.environ.get("RESULTS") or "{}")
    event = os.environ.get("GITHUB_EVENT_NAME") or "pull_request"   # no event: a skipped performance fails
    bad = problems(results, event=event)
    # GITHUB_WORKFLOW_REF is owner/repo/.github/workflows/<file>@<ref>; GITHUB_JOB is this job's id.
    ref, job = os.environ.get("GITHUB_WORKFLOW_REF", ""), os.environ.get("GITHUB_JOB", "")
    if ref and job:
        wf = pathlib.Path(os.environ.get("GITHUB_WORKSPACE", ".")) / ref.split("@", 1)[0].split("/", 2)[2]
        bad += gate_job_problem(wf.read_text(), job) if wf.is_file() else [f"workflow file {wf} not found to check `{job}`'s `if:`"]
    rows = [f"| {n} | {MARK[outcome(n, v, event)]} {(v or {}).get('result')}"
            f"{' (allowed: no base to compare on a ' + event + ')' if outcome(n, v, event) == 'allowed' else ''} |"
            for n, v in results.items()]
    print("\n".join(["## merge-gate", "", "| Check | Result |", "|---|---|", *rows, "",
                     "✅ every required check ran and passed" if not bad else "❌ not mergeable:",
                     *[f"- {b}" for b in bad]]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
