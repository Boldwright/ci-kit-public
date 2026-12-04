"""semgrep_split: when the free Semgrep packs leave the security job, prove they still gate. (Boldwright/ci-kit #74)

The security check ran two Semgrep scans back to back, the platform scan and the free rule packs, inside one job's
time limit. On Boldwright/obi-trading's 2-vCPU runners the full scans on a push to main grew past 20 minutes (15, 15,
16, then 20+), so main could not deploy. With `semgrep-packs-job: true` the security job runs only the platform scan
and the packs run in their own job (`check: semgrep-packs`), each with its own time limit (Research Gate 83081: no
benchmark ranks the options, and splitting is the one that drops no rule).

Moving the packs out must not drop them. The security job reads its own workflow file and fails unless:

  * some job in it runs `check: semgrep-packs` from ci-kit, and
  * every job that needs this security job (the merge gate) also needs that packs job,

so a failed, skipped or missing packs scan still blocks the merge. The workflow file and this job's id come from
GitHub (GITHUB_WORKFLOW_REF, GITHUB_JOB), never from the repo's inputs.

    python semgrep_split.py WORKFLOW.yml JOB_ID
"""
from __future__ import annotations

import os
import pathlib
import sys

import yaml

CHECK = "semgrep-packs"


def runs_check(job: dict, check: str) -> bool:
    """The job has a ci-kit step (Boldwright/ci-kit@..., or ./ inside ci-kit itself) with `check: <check>`."""
    for st in (job or {}).get("steps") or []:
        uses = str((st or {}).get("uses") or "")
        if (uses.startswith("Boldwright/ci-kit@") or uses == "./") and str(((st or {}).get("with") or {}).get("check")) == check:
            return True
    return False


def needs(job: dict) -> list[str]:
    n = (job or {}).get("needs") or []
    return [n] if isinstance(n, str) else list(n)


def problems(workflow: dict, job_id: str) -> list[str]:
    jobs = (workflow or {}).get("jobs") or {}
    if job_id not in jobs:
        return [f"job `{job_id}` is not in this workflow, so the semgrep-packs job cannot be checked"]
    packs = [j for j, body in jobs.items() if runs_check(body, CHECK)]
    if not packs:
        return ["semgrep-packs-job is true but no job in this workflow runs `check: semgrep-packs`: the free rule "
                "packs would not run at all. Add the job (README, Security) or set semgrep-packs-job: false"]
    out = []
    for gate, body in jobs.items():
        if job_id in needs(body) and not set(packs) & set(needs(body)):
            out.append(f"`{gate}` needs `{job_id}` but not the semgrep-packs job ({', '.join(packs)}): add it to "
                       f"`{gate}`'s needs, or a failed packs scan would not block")
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    path = pathlib.Path(argv[0])
    if not path.is_file():
        print(f"workflow file {path} not found, so the semgrep-packs job cannot be checked")
        return 1
    bad = problems(yaml.safe_load(path.read_text(encoding="utf-8")), argv[1])
    if bad:
        print("\n".join(f"❌ {b}" for b in bad))
        return 1
    print(f"Semgrep: free rule packs run in their own job and gate the merge (checked in {path.name})")
    return 0


if __name__ == "__main__":
    ref, job = os.environ.get("GITHUB_WORKFLOW_REF", ""), os.environ.get("GITHUB_JOB", "")
    if len(sys.argv) == 1 and ref and job:   # in the action: GitHub names the workflow file and this job
        wf = pathlib.Path(os.environ.get("GITHUB_WORKSPACE", ".")) / ref.split("@", 1)[0].split("/", 2)[2]
        sys.exit(main([str(wf), job]))
    sys.exit(main(sys.argv[1:]))
