"""socket_check: Socket's pull-request check on dependency behaviour passed for this PR's head commit. (2026-10-31)

Ported from client-a/ci-kit-fork #25 (its PR #39), Research Gate 69720. Socket is a GitHub app on the Boldwright
org: it reports a check run, "Socket Security: Pull Request Alerts", on each pull request's head commit, flagging
dependency behaviour (install scripts, network or shell access, typosquats, known malware) that vulnerability audits
(pip-audit, npm audit) do not look for. An app's check cannot be put in a repo's merge-gate `needs`, so this job waits
for it and reports its result, and the kit's merge-gate requires this job. What Socket blocks is set in Socket's own
settings; a Socket block is a stop for a person to review, not a verdict (the run found no independent measure of its
detection or false-positive rates).

Fails (exit 1) when, on a pull request, within --timeout seconds, the check run:
  * never appears on the head commit (the app is not installed or not enabled for this repo)
  * finishes with any conclusion other than success or neutral (failure, action_required, cancelled, timed_out)
On any other event (a push to main, the weekly schedule) there is no pull request for Socket to check, so it passes
and says so; merge-gate counts a skipped job as a failure, so the job runs and reports instead of being skipped.

    GH_TOKEN=... python socket_check.py --repo OWNER/REPO --sha HEAD_SHA [--timeout 900] [--every 20]
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
import urllib.request

APP = "socket-security"
NAME = "Socket Security: Pull Request Alerts"
PASS = {"success", "neutral"}
PR_EVENTS = {"pull_request", "pull_request_target"}


def fetch(repo: str, sha: str, token: str, api: str = "https://api.github.com") -> list[dict]:
    # check_name filters on the server, so a commit with more than 100 check runs (matrix jobs) still finds Socket's.
    query = urllib.parse.urlencode({"check_name": NAME, "per_page": 100})
    req = urllib.request.Request(f"{api}/repos/{repo}/commits/{sha}/check-runs?{query}",  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310 -- https GitHub API only  # nosemgrep: dynamic-urllib-use-detected
        return json.load(r).get("check_runs", [])


def judge(runs: list[dict]) -> tuple[str, str]:
    """('pass' | 'fail' | 'wait', reason) from the commit's check runs."""
    mine = [r for r in runs if (r.get("app") or {}).get("slug") == APP and r.get("name") == NAME]
    if not mine:
        return "wait", f"no {NAME} check on this commit yet"
    latest = max(mine, key=lambda r: r.get("started_at") or "")
    if latest.get("status") != "completed":
        return "wait", f"{NAME} is {latest.get('status')}"
    c = latest.get("conclusion")
    if c in PASS:
        return "pass", f"{NAME}: {c} ({latest.get('html_url', '')})"
    return "fail", f"{NAME}: {c}: open {latest.get('html_url', 'the check')} and fix or justify each alert"


def main(argv: list[str], get=fetch, sleep=time.sleep) -> int:
    def arg(n, d=None):
        return argv[argv.index(n) + 1] if n in argv else d
    repo, sha = arg("--repo", os.environ.get("GITHUB_REPOSITORY", "")), arg("--sha")
    timeout, every = int(arg("--timeout", "900")), int(arg("--every", "20"))
    token = os.environ.get("GH_TOKEN", "")
    head = "## Socket (dependency behaviour; ported from ci-kit-fork #25)\n"
    event = os.environ.get("GITHUB_EVENT_NAME", "pull_request")
    if event not in PR_EVENTS:
        print(f"{head}\nNot a pull request ({event}): Socket checks pull requests only, so there is nothing to wait for.\n")
        return 0
    if not sha:
        print(f"{head}\n❌ no head commit given (--sha): on a pull request the job must pass github.event.pull_request.head.sha\n")
        return 1
    waited, state, why = 0, "wait", ""
    while True:
        try:
            state, why = judge(get(repo, sha, token))
        except Exception as exc:  # noqa: BLE001 -- an API error is retried until the timeout, then fails
            state, why = "wait", f"the check runs could not be read ({type(exc).__name__}: give the job checks: read)"
        if state != "wait" or waited >= timeout:
            break
        sleep(every)
        waited += every
    if state == "wait":
        why = (f"{why} after {waited}s: the Socket GitHub app must be installed and enabled for {repo} "
               "(github.com/apps/socket-security)")
    print(f"{head}\n{'✅' if state == 'pass' else '❌'} {why}\n")
    return 0 if state == "pass" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
