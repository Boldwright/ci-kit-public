"""canary_plan: which security canaries this run needs (2026-10-30), printed as `list=<json>`.

Each canary plants one known violation and runs the whole security check (about 3.3 minutes, billed
as 4); nine of them ran on every push and every pull request event, about 1,500 of ci-kit's 2,190
billed minutes over 10-28..10-30 (Research Gate 69870 on per-job rounding).

  all nine   weekly (schedule), on demand (workflow_dispatch), and on a pull request that changes
             anything the security check is made of (SECURITY_PATHS), or when the changed files
             cannot be read (fail-closed)
  ["none"]   one placeholder entry that scans nothing: pushes to main (the pull request ran them),
             pull requests that leave the security check alone, and description-only edits whose
             commit already passed every canary
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prior_result  # noqa: E402

ALL = ["secret", "secret-inline-allow", "ignore-without-reason", "vuln-requirements", "vuln-pyproject",
       "unaudited-lockfile", "shell-injection", "unpinned-workflow", "unpinned-composite",
       "packs-shell-injection"]   # ci-kit #74: the packs in their own job catch it too
NONE = ["none"]
SECURITY_PATHS = {"action.yml", "requirements-scanners.txt", "requirements-semgrep.txt", "gitleaks.toml",
                  "gitleaks.ignore-none", "scripts/plant_canary.sh", "scripts/canary_plan.py",
                  "scripts/prior_result.py", ".github/workflows/ci.yml",
                  "scripts/semgrep_packs.sh", "scripts/semgrep_timeouts.py", "scripts/semgrep_split.py"}


def changed_files() -> list[str] | None:
    r = subprocess.run(["git", "diff", "--name-only", "HEAD^1", "HEAD"], capture_output=True, text=True)
    return r.stdout.split() if r.returncode == 0 else None


def plan(event_name: str, event: dict, changed: list[str] | None, runs: list[dict]) -> list[str]:
    if event_name == "push":
        return NONE
    if event_name != "pull_request":
        return ALL
    if event.get("action") in prior_result.METADATA_ACTIONS and all(prior_result.hit(event, event_name, f"canary: {c}", runs) for c in ALL):
        return NONE
    if changed is None or set(changed) & SECURITY_PATHS:
        return ALL
    return NONE


def main() -> int:
    event = json.load(open(os.environ["GITHUB_EVENT_PATH"])) if os.environ.get("GITHUB_EVENT_PATH") else {}
    name = os.environ.get("GITHUB_EVENT_NAME", "")
    sha = (event.get("pull_request") or {}).get("head", {}).get("sha", "")
    runs = prior_result.check_runs(os.environ.get("GITHUB_REPOSITORY", ""), sha) if sha and event.get("action") in prior_result.METADATA_ACTIONS else []
    out = plan(name, event, changed_files() if name == "pull_request" else [], runs)
    print(f"list={json.dumps(out)}")
    print(f"canaries: {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
