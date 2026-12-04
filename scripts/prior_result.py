"""prior_result: on a description-only edit, reuse a check's result for the same commit (2026-10-30).

ci-kit's workflow re-runs on `edited` so merge-gate re-reads "In three sentences". The code did not
change, so re-running the security scan, the 9 canaries and the mutation check (about 40 billed
minutes, GitHub rounds every job up to a whole minute; Research Gate 69870) proves nothing new.

    python scripts/prior_result.py "<check name>"     # prints hit=true|false to $GITHUB_OUTPUT

hit=true only when ALL hold, otherwise the job runs in full (fail-closed):
  * the event is a pull_request `edited`, `labeled` or `unlabeled`: metadata only, the code did not change (never on
    opened, synchronize, reopened, push or schedule). A type label decides which pr-summary sections apply, so a label
    change re-runs pr-summary at once without re-running the heavy jobs (ci-kit-fork #81).
  * a check run with exactly that name on exactly this head commit concluded `success`
A failed, cancelled, skipped or missing earlier result means the work runs again.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys


def check_runs(repo: str, sha: str) -> list[dict]:
    out = subprocess.run(["gh", "api", "--paginate", f"repos/{repo}/commits/{sha}/check-runs?per_page=100",
                          "--jq", ".check_runs[] | {name, status, conclusion}"],
                         capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        return []
    return [json.loads(l) for l in out.stdout.splitlines() if l.strip()]


METADATA_ACTIONS = ("edited", "labeled", "unlabeled")


def hit(event: dict, event_name: str, name: str, runs: list[dict]) -> bool:
    if event_name != "pull_request" or event.get("action") not in METADATA_ACTIONS:
        return False
    return any(r.get("name") == name and r.get("status") == "completed" and r.get("conclusion") == "success"
               for r in runs)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    name = argv[0]
    event = json.load(open(os.environ["GITHUB_EVENT_PATH"])) if os.environ.get("GITHUB_EVENT_PATH") else {}
    sha = (event.get("pull_request") or {}).get("head", {}).get("sha", "")
    runs = check_runs(os.environ.get("GITHUB_REPOSITORY", ""), sha) if sha else []
    h = hit(event, os.environ.get("GITHUB_EVENT_NAME", ""), name, runs)
    print(f"{name}: {'reusing the passing result for ' + sha[:7] + ' (description or label change only)' if h else 'running in full'}")
    if os.environ.get("GITHUB_OUTPUT"):
        open(os.environ["GITHUB_OUTPUT"], "a").write(f"hit={'true' if h else 'false'}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
