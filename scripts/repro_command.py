"""repro_command: the one line a failed check prints so an agent reproduces it locally instead of guessing
(Boldwright/ci-kit#100, agent harness layer H; motivating mistake client-a/platform#1108).

The action runs this when a check step fails. It writes `Reproduce locally: <exact command>` to the job log and the
run Summary. agent/ci_red_guard.py reads that line from the failed log and requires that exact command to pass in
`agent/repro.py run --run <id> -- <command>` on the commit being pushed. `$CI_KIT` is the path of a ci-kit checkout;
repro.py expands it when it runs and records the command as written. A check that only reads GitHub or a cloud
account prints `Cannot reproduce locally:` with the reason instead.

    python repro_command.py <check>         (env: GITHUB_REPOSITORY, GITHUB_BASE_REF)
"""
from __future__ import annotations

import os
import sys

KIT = "$CI_KIT/scripts"
LOCAL = {
    "descriptions": f"python {KIT}/check_test_descriptions.py",
    "skips": f"python -m pytest -q --junitxml=junit.xml; python {KIT}/check_skips.py --junit junit.xml",
    "pr-summary": f"python {KIT}/check_pr_summary.py --body pr-body.md --repo {{repo}}",
    "planned-tests": f"python {KIT}/check_planned_tests.py",
    "otel-contract": f"python -m pytest -q -p otel_capture; python {KIT}/check_otel_contract.py",
    "fix-proof": f"python {KIT}/fix_proof.py --base origin/{{base}} --test-command \"python -m pytest -q\"",
    "issue-research": f"python {KIT}/issue_research.py",
    "wiring": f"python {KIT}/check_wiring.py --base origin/{{base}}",
    "pre-review": f"python {KIT}/pre_review_audit.py --base origin/{{base}}",
    "signal-proofs": f"python {KIT}/prove_signals.py --test-command \"python -m pytest -q\"",
    # quality gates and static-site checks added on main after layer H was written (#86331, #112)
    "site-gate": f"python {KIT}/site_gate.py check dist",
    "plan-order": f"terraform show -json plan.out > plan.json; python {KIT}/plan_order.py plan.json .",
}
REMOTE = {
    "merge-gate": "it only reports the jobs above it; reproduce the first one that failed",
    "socket": "it reads the Socket app's check on GitHub; open that check's alerts",
    "security": "the scanners run in CI with their pinned rule packs; read the finding in the log",
    "semgrep-packs": "it runs the pinned Semgrep rule packs in CI; read the finding in the log",
    "performance": "it times base and head four times on the CI machine; read the slower operation in the log",
    "fix-shape": "it reads the pull request's labels and files on GitHub; read the finding in the log",
    "rbac-review": "it reads the live cloud account", "cost-review": "it reads the live cloud account",
    "infra-review": "it reads the live cloud account", "adoption-report": "it reads every repository's runs",
    "web-smoke": "it requests the live host after a deploy; open the failing URL from the log",
    "media-gate": "it reads this repo's video inputs and approved-video manifest; run the media_gate.py line from the log",
    "copy-lint": "it reads this repo's copy paths, rules and golden set; run the copy_lint.py line from the log",
    "tree-carry": f"python {KIT}/tree_carry.py --repo {{repo}} --sha <merge commit> --gate merge-gate --code-job <job>",
}


def line(check: str, repo: str = "", base: str = "main") -> str:
    """The Reproduce or Cannot-reproduce line for a check. Pure."""
    if check in LOCAL:
        return "Reproduce locally: " + LOCAL[check].format(repo=repo or "OWNER/REPO", base=base or "main")
    return f"Cannot reproduce locally: `{check}` {REMOTE.get(check, 'has no local command yet; read the failed log')}"


def main(argv=None) -> int:
    check = (argv or sys.argv[1:] or [""])[0]
    out = line(check, os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_BASE_REF", "") or "main")
    print(out)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(f"\n**{out}**\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
