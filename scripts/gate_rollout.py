"""gate_rollout: report-only first, then blocking, decided from the repo's own pull requests (Thor 2026-11-16, RFC
"CI gates for fixes that are notes", decision 2).

A new gate (wiring, fix-shape, pre-review) first runs report-only: it writes its findings and exits 0. Each pull
request it flags gets the label `gate:<check>`. A person who finds a finding wrong adds `audit-false-positive` to the
pull request. The gate promotes itself to blocking (exit 1 on findings) once at least PROMOTE_AFTER pull requests
carry its label and at least PRECISION of them do not also carry `audit-false-positive`. No study gives these
detectors a false-positive rate (Research Gate 163196), so the rate is measured here before the gate can block.

State lives in GitHub labels only, so every run reads the same answer and nothing is stored by hand. When the labels
cannot be read, the gate stays report-only and says so: an unreadable count never turns a report into a block.

    mode = gate_rollout.mode("wiring")            # "report" or "block", with the counts behind it
    gate_rollout.flag("wiring", pr_number)        # label the pull request (needs pull-requests: write)
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

PROMOTE_AFTER = 20
PRECISION = 0.80
FALSE_POSITIVE = "audit-false-positive"
API = "https://api.github.com"


def label(check: str) -> str:
    return f"gate:{check}"


def decide(flagged: int, false_positives: int) -> str:
    """'block' once PROMOTE_AFTER pull requests were flagged and at least PRECISION of them were right. Pure."""
    if flagged < PROMOTE_AFTER:
        return "report"
    return "block" if (flagged - false_positives) / flagged >= PRECISION else "report"


def _get(path: str, token: str) -> dict:
    req = urllib.request.Request(f"{API}/{path}", headers={  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "User-Agent": "ci-kit-gate"})
    with urllib.request.urlopen(req, timeout=20) as r:  # nosemgrep: dynamic-urllib-use-detected
        return json.loads(r.read())


def _count(query: str, token: str, get=_get) -> int:
    return int(get("search/issues?" + urllib.parse.urlencode({"q": query, "per_page": 1}), token)["total_count"])


def mode(check: str, repo: str | None = None, token: str | None = None, get=_get) -> dict:
    """{'mode', 'flagged', 'false_positives', 'note'} for this check in this repo."""
    repo = repo or os.environ.get("GITHUB_REPOSITORY", "")
    token = token if token is not None else os.environ.get("GITHUB_TOKEN", "")
    if not (repo and token):
        return {"mode": "report", "flagged": None, "false_positives": None,
                "note": "rollout state unreadable (no repository or token): report-only"}
    base = f'repo:{repo} is:pr label:"{label(check)}"'
    try:
        flagged = _count(base, token, get)
        fps = _count(f'{base} label:"{FALSE_POSITIVE}"', token, get)
    except (urllib.error.URLError, OSError, KeyError, ValueError) as exc:
        return {"mode": "report", "flagged": None, "false_positives": None,
                "note": f"rollout state unreadable ({type(exc).__name__}): report-only"}
    m = decide(flagged, fps)
    return {"mode": m, "flagged": flagged, "false_positives": fps,
            "note": f"{flagged} flagged pull request(s), {fps} marked {FALSE_POSITIVE}: {m}"
                    + ("" if m == "block" else f" (blocks after {PROMOTE_AFTER} at {int(PRECISION * 100)}% precision)")}


def _send(method: str, path: str, token: str, body) -> int:
    req = urllib.request.Request(f"{API}/{path}", data=json.dumps(body).encode(), method=method, headers={  # nosemgrep: dynamic-urllib-use-detected
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "User-Agent": "ci-kit-gate"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:  # nosemgrep: dynamic-urllib-use-detected
            return r.status
    except urllib.error.HTTPError as exc:
        return exc.code


def flag(check: str, number, repo: str | None = None, token: str | None = None, send=_send) -> bool:
    """Put `gate:<check>` on the pull request (creating the label the first time). False when it could not."""
    repo = repo or os.environ.get("GITHUB_REPOSITORY", "")
    token = token if token is not None else os.environ.get("GITHUB_TOKEN", "")
    if not (repo and token and number):
        return False
    try:
        send("POST", f"repos/{repo}/labels", token, {"name": label(check), "color": "c5def5",
                                                     "description": f"Flagged by the ci-kit {check} gate"})
        return send("POST", f"repos/{repo}/issues/{number}/labels", token, {"labels": [label(check)]}) in (200, 201)
    except (urllib.error.URLError, OSError):
        return False


def exit_code(findings: list, state: dict) -> int:
    """1 only when there are findings and the gate has been promoted to blocking. Pure."""
    return 1 if findings and state.get("mode") == "block" else 0
