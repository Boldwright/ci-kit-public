"""exemptions: every exemption from a ci-kit gate is time-boxed and tracked by a GitHub issue. (2026-10-31)

The shared form of the rule check_otel_contract.py applies to [[exemptions]] (exemption_problems and github_tracker,
research record 67056). ci-kit-fork generalised it into this module (ci-kit-fork #8, Research Gate 68174) and it is
ported back from there unchanged in behaviour, so every exemption file a check reads shares one rule:
  * ci-skips.toml         [[skip]]       a test that may skip in CI            (check_skips.py)
  * perf-exemptions.toml  [[exemption]]  a span that may get slower or busier  (perf_compare.py)
check_otel_contract.py keeps its own copy for now (its issues carry an OTel-specific marker and text); moving it onto
this module is a separate change, so the two OTel branches in flight are not touched here.

An exemption fails the gate when:
  * its `expires` date has passed, or is more than MAX_EXEMPT_DAYS (14) days out: renewing means re-reading it
  * no GitHub issue tracks it: the check finds the issue by a marker in its body, or opens one (the job needs
    `issues: write` and GH_TOKEN), and fails when it can do neither
  * its issue was closed while the exemption is still in the file: closing the issue means the work is done,
    so the entry must go in the same PR
Every exemption is printed first on the run's Summary page, with its issue, expiry and reason.
"""
from __future__ import annotations

import datetime
import json
import os
import urllib.request

MAX_EXEMPT_DAYS = 14


def marker(kind: str, key: str) -> str:
    """The comment that ties an issue to one exemption. Invisible on GitHub, found by search of the body."""
    return f"<!-- ci-kit:exemption:{kind}:{key} -->"


def expiry_problem(where: str, expires: datetime.date, today: datetime.date) -> str | None:
    """Why this expiry date is not acceptable, or None."""
    if expires < today:
        return f"{where}: expired {expires}. Fix it, or re-read it and renew it for at most {MAX_EXEMPT_DAYS} days"
    if (expires - today).days > MAX_EXEMPT_DAYS:
        return f"{where}: expires {expires}, more than {MAX_EXEMPT_DAYS} days out. An exemption is re-read at least every {MAX_EXEMPT_DAYS} days"
    return None


def github_tracker(repo: str, token: str, api: str = "https://api.github.com"):
    """tracker(kind, key, entry) -> {number, state, url, created}: finds the exemption's issue by its marker
    (open or closed), or opens it. Raises when the API refuses (no issues: write, no repo)."""
    def call(method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(f"{api}/{path}", method=method,  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                              "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310 -- https GitHub API only  # nosemgrep: dynamic-urllib-use-detected
            return json.load(r)

    def find(mark: str) -> list[dict]:
        found, page = [], 1
        while True:
            batch = call("GET", f"repos/{repo}/issues?state=all&per_page=100&page={page}")
            found += [i for i in batch if "pull_request" not in i and mark in (i.get("body") or "")]
            if len(batch) < 100:
                return found
            page += 1

    def pick(found: list[dict]) -> dict | None:
        """The lowest-numbered open issue, else the newest closed one (so a closed owner still fails)."""
        open_ = sorted((i for i in found if i["state"] == "open"), key=lambda i: i["number"])
        if open_:
            return open_[0]
        return max(found, key=lambda i: i["number"]) if found else None

    def tracker(kind: str, key: str, entry: dict) -> dict:
        mark = marker(kind, key)
        hit = pick(find(mark))
        if hit:
            return {"number": hit["number"], "state": hit["state"], "url": hit["html_url"], "created": False}
        body = (f"{mark}\n\nci-kit exempts the **{kind}** `{key}` until **{entry['expires']}**.\n\n"
                f"Reason: {entry.get('reason', '')}\n\nFix in a later PR, then remove the entry and close this issue with "
                f"that PR. The check fails if this issue is closed while the entry is still there, and when the entry "
                f"expires (at most {MAX_EXEMPT_DAYS} days at a time).")
        mine = call("POST", f"repos/{repo}/issues", {"title": f"ci-kit {kind} exemption: {key} (expires {entry['expires']})", "body": body})
        # Two runs can open one each at the same moment: keep the lowest-numbered open one, close our own copy.
        owner = pick(find(mark)) or mine
        if owner["number"] != mine["number"]:
            call("PATCH", f"repos/{repo}/issues/{mine['number']}", {"state": "closed", "state_reason": "not_planned",
                                                                    "body": f"Duplicate of #{owner['number']} (opened by a concurrent run).\n\n{body}".replace(mark, "")})
            return {"number": owner["number"], "state": owner["state"], "url": owner["html_url"], "created": False}
        return {"number": mine["number"], "state": mine["state"], "url": mine["html_url"], "created": True}
    return tracker


def tracker_from_env():
    """The GitHub tracker when the job has GH_TOKEN and GITHUB_REPOSITORY, else None (which fails any exemption)."""
    token, repo = os.environ.get("GH_TOKEN", ""), os.environ.get("GITHUB_REPOSITORY", "")
    return github_tracker(repo, token, os.environ.get("GITHUB_API_URL", "https://api.github.com")) if token and repo else None


def track(kind: str, key: str, entry: dict, tracker) -> tuple[str, list[str]]:
    """(issue cell for the report, problems). No tracker, a tracker error or a closed issue each fail."""
    where = f"{kind} exemption {key}"
    if tracker is None:
        return "none", [f"{where}: no issue tracker (GH_TOKEN with issues: write and GITHUB_REPOSITORY): every exemption needs an issue"]
    try:
        t = tracker(kind, key, entry)
    except Exception as exc:  # noqa: BLE001 -- any failure to track it means it is not tracked
        return "none", [f"{where}: its issue could not be found or opened ({type(exc).__name__}): give the job issues: write"]
    cell = f"[#{t['number']}]({t['url']}){' (opened by this run)' if t['created'] else ''}"
    if t["state"] != "open":
        return cell, [f"{where}: issue #{t['number']} is closed but the exemption is still listed: remove it, or reopen the issue if the work is not done"]
    return cell, []


def report(kind: str, rows: list[tuple[str, str, str, str]]) -> list[str]:
    """Markdown block printed first on the Summary page: (key, expires, issue, reason) per exemption."""
    if not rows:
        return []
    return [f"## ⚠️ {kind.capitalize()} exemptions (each expires within {MAX_EXEMPT_DAYS} days and is tracked by an issue)", "",
            "| Exempted | Expires | Issue | Reason |", "|---|---|---|---|",
            *[f"| `{k}` | {e} | {i} | {r} |" for k, e, i, r in rows], ""]
