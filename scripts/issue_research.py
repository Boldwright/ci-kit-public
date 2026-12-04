"""issue_research: a fix or change proposed in an issue cites its research, like a pull request does. (2026-10-31)

Ported from client-a/ci-kit-fork #26 (its PR #39), Research Gate 69741. pr-summary already requires a pull
request to name a Research Gate run with a saved, scholarly, non-HOLD record whose figures match its evidence. A
proposal written as an issue (the plan, before any code) is where the approach is chosen, so it is held to the same
rule, through the same function (check_pr_summary.research_problems), so the two can never disagree. The run found no
study showing that required design rationale improves decisions, so this is policy, stated as such.

An issue is a proposal when it carries the `proposal` label, or a "## Proposed fix" / "## Proposal" heading. For a
proposal, this runs check_pr_summary.research_problems on the issue body against the repo's docs/research/, labels
the issue `needs-research` while it fails and removes the label once it passes, or once the issue stops being a
proposal (its label or heading removed). Run from a workflow on `issues: [opened, edited, reopened, labeled,
unlabeled]` with `issues: write`; the figure notices pr-summary prints are printed here too and do not fail.

    python issue_research.py [--body-file FILE --labels a,b]     # without GITHUB_EVENT_PATH, for local runs
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check_pr_summary  # noqa: E402

LABEL = "proposal"
NEEDS = "needs-research"
HEADING = re.compile(r"^#{2,3}\s+(Proposed fix|Proposal)\b", re.M | re.I)


def is_proposal(body: str, labels: list[str]) -> bool:
    return LABEL in labels or bool(HEADING.search(body or ""))


def problems(body: str, labels: list[str], root: str = ".", notices: list[str] | None = None) -> list[str]:
    """Why the proposal is not ready ([] when it cites saved, scholarly, non-HOLD records, or is not a proposal)."""
    if not is_proposal(body, labels):
        return []
    return check_pr_summary.research_problems(body, root, notices)


def _api(method: str, path: str, body=None):
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    req = urllib.request.Request(f"{api}/{path}", method=method,  # nosemgrep: dynamic-urllib-use-detected -- fixed GitHub API host
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {os.environ.get('GH_TOKEN', '')}",
                                          "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310 -- https GitHub API only  # nosemgrep: dynamic-urllib-use-detected
        return json.load(r) if r.status != 204 else None


def main(argv: list[str], api=_api) -> int:
    issue, repo = None, os.environ.get("GITHUB_REPOSITORY", "")
    if "--body-file" in argv:
        body = pathlib.Path(argv[argv.index("--body-file") + 1]).read_text()
        labels = (argv[argv.index("--labels") + 1].split(",") if "--labels" in argv else [])
    else:
        ev = json.loads(pathlib.Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
        issue = ev.get("issue") or {}
        body, labels = issue.get("body") or "", [lb["name"] for lb in issue.get("labels", [])]
    proposal = is_proposal(body, labels)
    notices: list[str] = []
    bad = problems(body, labels, os.environ.get("GITHUB_WORKSPACE", "."), notices) if proposal else []
    if issue is not None and repo:
        n = issue["number"]
        if bad and NEEDS not in labels:
            api("POST", f"repos/{repo}/issues/{n}/labels", {"labels": [NEEDS]})
        if not bad and NEEDS in labels:
            api("DELETE", f"repos/{repo}/issues/{n}/labels/{NEEDS}")
    print("## Proposal research (ported from ci-kit-fork #26)\n")
    if not proposal:
        print("Not a proposal (no `proposal` label, no \"## Proposed fix\" heading): nothing to check.")
        return 0
    print("✅ the proposal cites its research" if not bad else "❌ " + "\n- ".join(["the proposal is not ready:", *bad]))
    if notices:
        print("\n### Research notices (not blocking)\n")
        print("\n".join(f"- {n}" for n in notices))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
