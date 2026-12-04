"""check_planned_tests: every open planned-test issue is still inside its due date. (ci-kit, 2026-10-31)

A pull request's "Not tested" items each link an open issue labelled planned-test with a "Due: YYYY-MM-DD" line
(check_pr_summary.untested_problems). Writing the promise down is not enough: recorded test debt is the debt category
least likely to be repaid (Research Gate 70342, item 1). This check runs weekly in each repo that uses ci-kit and
fails the run when any open planned-test issue is past its date or has no date, so a broken promise turns a run red
instead of waiting to be noticed. An issue closes only with a link to the run that proves the test.

The issues come from the GitHub API with the job token (`issues: read`). Any API failure fails the check: an
unreadable list proves nothing.

    python check_planned_tests.py
"""
from __future__ import annotations

import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_pr_summary import PLANNED_LABEL, due_date, github_fetch  # noqa: E402

MAX_PAGES = 50   # 5,000 open planned tests in one repository is already a broken process


def open_planned(fetch, repo: str) -> list[dict]:
    """Every open issue labelled planned-test (pull requests dropped), across all pages."""
    out = []
    for page in range(1, MAX_PAGES + 1):
        batch = fetch(f"repos/{repo}/issues?labels={PLANNED_LABEL}&state=open&per_page=100&page={page}") or []
        out += [i for i in batch if "pull_request" not in i]
        if len(batch) < 100:
            return out
    raise RuntimeError(f"more than {MAX_PAGES * 100} open {PLANNED_LABEL} issues")


def problems(issues: list[dict], today: datetime.date) -> list[str]:
    """One line per issue that has no due date or whose due date has passed."""
    out = []
    for i in issues:
        due = due_date(i.get("body") or "")
        if due is None:
            out.append(f"#{i.get('number')} {i.get('title')}: no Due: YYYY-MM-DD line, so nobody can tell when it is late")
        elif due < today:
            out.append(f"#{i.get('number')} {i.get('title')}: overdue by {(today - due).days} days (due {due.isoformat()})")
    return out


def main(fetch=github_fetch, today: datetime.date | None = None) -> int:
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    today = today or datetime.datetime.now(datetime.timezone.utc).date()
    try:
        issues = open_planned(fetch, repo)
    except Exception as exc:  # noqa: BLE001 -- fail closed
        print(f"## Planned tests: ❌ could not list open {PLANNED_LABEL} issues of {repo} ({type(exc).__name__}: {exc})")
        return 1
    bad = problems(issues, today)
    print(f"## Planned tests: {'❌' if bad else '✅'} {len(issues) - len(bad)} of {len(issues)} open {PLANNED_LABEL} "
          f"issues are inside their due date ({today.isoformat()})\n")
    print("\n".join(f"- {b}" for b in bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
