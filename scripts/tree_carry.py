#!/usr/bin/env python3
"""Tree carry: main's push run of the gate reuses the pull request's results when it would re-test the same tree.

    python scripts/tree_carry.py --repo OWNER/REPO --sha MERGE_SHA [--gate merge-gate] [--needs "scope pytest ..."]
    python scripts/tree_carry.py --perf --repo OWNER/REPO --sha PR_HEAD_SHA
    # each prints carried=..., why=... (and results=...) lines for $GITHUB_OUTPUT

Ported from client-a/platform tools/tree_carry.py (2026-11-30), with the gate name and the needs list as
arguments so any Boldwright or Client A repo whose main is strict (up to date before merge) can use it.

Why (audit claude/client-a-ci-runaway-claude-fixing-audit-2026-11-30.md section 1.5): main requires a PR to be up to date
before it merges (ruleset strict, #503), so the merge commit's tree is the tree merge-gate just passed on the PR's head:
15 of 15 merges sampled on 2026-11-29/30 were byte-identical. Main's push run then re-tested that tree in full, 231
runs and 4,727 runner-minutes in 14 days, 19% of all CI. Research Gate 274189 (APPROVED) found no source showing any
defect-detection gain from re-running an identical, already-tested tree. Flaky failures (9.8 to 16.3% of failed
pipeline runs in an 8.8-billion-execution study) are what a re-run mostly finds.

The carry applies only when ALL of these hold, and anything unreadable means a full run (fail closed):
1. the pushed commit is a merge with exactly two parents;
2. its tree is the second parent's tree (the PR head that was tested), byte for byte;
3. the newest completed CODE run of merge-gate on that PR head (a pull_request run whose `scope` job ran, not a
   description-edit run) ended success.
Then the heavy jobs skip and merge-gate judges the PR run's own job results, so every required check still has to
have passed, on that exact tree. A non-hermetic test or a drifted runner image is what this gives up: the nightly full
runs (runner-tests-nightly, mutation-full, performance-nightly, nightly-full-scan) still run the whole tree every day.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.request

GATE = "merge-gate"
CODE_JOB = "scope"   # the job a code run runs and a description-edit run skips; consumer-repo's is `plan`
# the default needs keys whose results are carried (client-a-platform merge-gate.yml); a repo passes its own with --needs
NEEDS_DEFAULT = NEEDS = ("scope", "pytest", "runner-tests", "mutation-check", "descriptions", "skips", "otel-contract", "guardrails",
         "performance", "fix-proof", "socket", "pr-summary")


def job_result(jobs: list[dict], key: str) -> str | None:
    """A needs key's result from a run's jobs: the job of that name or its matrix legs `key (..)` (as the kit's
    check_merge_gate._job_result). Pure."""
    legs = [j for j in jobs if j.get("name") == key or str(j.get("name", "")).startswith(key + " (")]
    if not legs:
        return None
    got = [j.get("conclusion") or j.get("status") for j in legs]
    if all(c == "success" for c in got):
        return "success"
    if all(c == "skipped" for c in got):
        return "skipped"
    return next(c for c in got if c not in ("success", "skipped"))


def is_code_run(jobs: list[dict]) -> bool:
    """A code run's CODE_JOB (`scope` by default) ran. A description-edit run skips it (merge-gate.yml). Pure."""
    return job_result(jobs, CODE_JOB) not in (None, "skipped")


def decide(parents: list[str], tree: str, parent_tree: str | None, runs: list[dict],
           jobs_of) -> tuple[bool, str, dict]:
    """(carried, why, results keyed by needs name). Pure apart from jobs_of(run) -> list of jobs or None."""
    if len(parents) != 2:
        return False, f"not a two-parent merge ({len(parents)} parent(s)): full run", {}
    if not parent_tree or tree != parent_tree:
        return False, f"the merge tree differs from the PR head {parents[1][:7]}'s tree: full run", {}
    mine = sorted((r for r in runs if r.get("name") == GATE and r.get("head_sha") == parents[1]
                   and r.get("event") == "pull_request" and r.get("status") == "completed"),
                  key=lambda r: r.get("created_at", ""), reverse=True)
    for run in mine:
        jobs = jobs_of(run)
        if jobs is None:
            return False, f"the jobs of run {run.get('id')} could not be read: full run", {}
        if not is_code_run(jobs):
            continue   # a description-edit run: its code jobs were carried, look for the code run itself
        if run.get("conclusion") != "success":
            return False, f"the PR's code run {run.get('html_url')} ended {run.get('conclusion')}: full run", {}
        results = {k: {"result": r} for k in NEEDS if (r := job_result(jobs, k)) is not None}
        return True, f"tree {tree[:7]} is the PR head {parents[1][:7]}'s, which passed in {run.get('html_url')}", results
    return False, f"no completed code run of {GATE} on the PR head {parents[1][:7]}: full run", {}


MAIN_MERGE = ("Merge branch 'main'", "Merge remote-tracking branch 'origin/main'")


def decide_perf(message: str, parents: list[str], runs: list[dict], jobs_of) -> tuple[bool, str]:
    """Whether a PR head's performance check can be carried from the head before it. Pure apart from jobs_of.

    The merge queue's update (and a person's merge of main) puts a merge of main on top of a PR head. perf-plan selects
    the tests the PR's own diff can affect, the same selection as on the head before, so a second base-against-head
    timing measures nothing new about the PR, and on shared runners it mostly measures noise: performance was named in
    18 of 70 queue drops in 14 days, 23 of the 45 failed-check drops on a merge-of-main head (audit 2026-11-30;
    Research Gate 274189: flaky failures are 9.8 to 16.3% of failed pipeline runs). Carried only when the head is a
    two-parent merge of main and the newest completed code run of merge-gate on the first parent (the PR head before
    it) passed `performance`. A change main brings is measured by its own PR and by performance-nightly."""
    if len(parents) != 2 or not message.startswith(MAIN_MERGE):
        return False, "not a merge of main: measure"
    mine = sorted((r for r in runs if r.get("name") == GATE and r.get("head_sha") == parents[0]
                   and r.get("event") == "pull_request" and r.get("status") == "completed"),
                  key=lambda r: r.get("created_at", ""), reverse=True)
    for run in mine:
        jobs = jobs_of(run)
        if jobs is None:
            return False, "the previous head's jobs could not be read: measure"
        if not is_code_run(jobs):
            continue
        if job_result(jobs, "performance") == "success":
            return True, f"a merge of main onto {parents[0][:7]}, whose performance passed in {run.get('html_url')}"
        return False, f"performance did not pass on the previous head {parents[0][:7]}: measure"
    return False, f"no code run on the previous head {parents[0][:7]}: measure"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()


def api(path: str):
    req = urllib.request.Request(f"{os.environ.get('GITHUB_API_URL', 'https://api.github.com')}/{path}",  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
                                 headers={"Authorization": f"Bearer {os.environ.get('GH_TOKEN', '')}",
                                          "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310 -- the GitHub API host only  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
        return json.load(r)


def main(argv=None, git=git, api=api) -> int:
    global GATE, NEEDS, CODE_JOB
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--repo", required=True)
    ap.add_argument("--sha", required=True)
    ap.add_argument("--perf", action="store_true", help="the PR head's performance carry (perf-plan), read from the API")
    ap.add_argument("--gate", default=GATE, help="the required workflow's name")
    ap.add_argument("--needs", default="", help="space-separated needs keys to carry (default: client-a-platform's)")
    ap.add_argument("--code-job", default="scope", help="the job every code run runs and an edit run skips")
    a = ap.parse_args(argv)
    GATE, CODE_JOB = a.gate, a.code_job
    if a.needs.strip():
        NEEDS = tuple(a.needs.split())
    if a.perf:
        try:
            commit = api(f"repos/{a.repo}/commits/{a.sha}")
            parents = [p["sha"] for p in commit.get("parents", [])]
            message = (commit.get("commit") or {}).get("message") or ""
            runs = (api(f"repos/{a.repo}/actions/runs?head_sha={parents[0]}&event=pull_request&per_page=30")
                    .get("workflow_runs", [])) if len(parents) == 2 and message.startswith(MAIN_MERGE) else []

            def perf_jobs(run):
                try:
                    return api(f"repos/{a.repo}/actions/runs/{run['id']}/jobs?per_page=100").get("jobs", [])
                except Exception:  # noqa: BLE001
                    return None
            carried, why = decide_perf(message, parents, runs, perf_jobs)
        except Exception as exc:  # noqa: BLE001 -- fail closed: measure
            carried, why = False, f"could not decide ({type(exc).__name__}): measure"
        print(f"carried={'true' if carried else 'false'}")
        print(f"why={why}")
        print(f"performance carry: {why}", file=sys.stderr)
        return 0
    try:
        parents = git("rev-list", "--parents", "-n", "1", a.sha).split()[1:]
        tree = git("rev-parse", f"{a.sha}^{{tree}}")
        parent_tree = git("rev-parse", f"{parents[1]}^{{tree}}") if len(parents) == 2 else None
        runs = (api(f"repos/{a.repo}/actions/runs?head_sha={parents[1]}&event=pull_request&per_page=30")
                .get("workflow_runs", [])) if len(parents) == 2 and tree == parent_tree else []

        def jobs_of(run):
            try:
                return api(f"repos/{a.repo}/actions/runs/{run['id']}/jobs?per_page=100").get("jobs", [])
            except Exception:  # noqa: BLE001
                return None
        carried, why, results = decide(parents, tree, parent_tree, runs, jobs_of)
    except Exception as exc:  # noqa: BLE001 -- fail closed: anything unreadable runs the whole gate
        carried, why, results = False, f"could not decide ({type(exc).__name__}): full run", {}
    print(f"carried={'true' if carried else 'false'}")
    print(f"why={why}")
    print(f"results={json.dumps(results, separators=(',', ':'))}")
    print(f"tree carry: {why}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
