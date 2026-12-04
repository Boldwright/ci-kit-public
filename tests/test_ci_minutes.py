"""Actions minutes (2026-10-30): ci-kit's own workflow must not pay twice for the same proof.

GitHub bills every job rounded up to a whole minute (Research Gate 69870). On 10-29 ci-kit billed
about 1,270 minutes, mostly 9 canaries on every push and every pull request event. These tests hold:
one run per change, superseded runs cancelled, canaries only when the security check changes (and
weekly), and a description-only edit reuses a commit's passing results instead of rescanning.
Every rule fails closed: anything it cannot prove runs in full.
"""
import json
import pathlib
import re
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import canary_plan as cp  # noqa: E402
import prior_result as pr  # noqa: E402

WF = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())
ON = WF.get("on") or WF.get(True)
EDIT = {"action": "edited", "pull_request": {"head": {"sha": "abc"}}}
PUSH_PR = {"action": "synchronize", "pull_request": {"head": {"sha": "abc"}}}
OK = lambda name: {"name": name, "status": "completed", "conclusion": "success"}  # noqa: E731


def test_branch_pushes_no_longer_run_everything_twice():
    """Only pushes to main start a run, so a pull request's commits are not tested once per push and again per PR event."""
    assert ON["push"] == {"branches": ["main"]}


def test_a_newer_push_cancels_the_older_pull_request_run():
    """Runs are grouped per pull request, and a newer push cancels the run it replaces."""
    assert "pull_request.number" in WF["concurrency"]["group"]
    assert "pull_request" in str(WF["concurrency"]["cancel-in-progress"])


def test_every_canary_still_runs_weekly():
    """A weekly scheduled run exercises every canary, so a scanner update that stops catching something still turns red."""
    assert any("cron" in s for s in ON["schedule"])
    assert cp.plan("schedule", {}, None, []) == cp.ALL and cp.plan("workflow_dispatch", {}, [], []) == cp.ALL


def test_canary_list_matches_every_case_plant_canary_can_plant():
    """The planned canary list is exactly the set of cases plant_canary.sh knows, so none is dropped silently."""
    sh = (ROOT / "scripts" / "plant_canary.sh").read_text()
    cases = {l.strip()[:-1] for l in sh.splitlines() if l.strip().endswith(")") and l.startswith("  ") and " " not in l.strip()}
    assert set(cp.ALL) == cases, cases


def test_a_change_to_the_security_check_runs_every_canary():
    """A pull request that changes the action, the scanner pins, gitleaks rules or the canaries runs all nine."""
    for f in cp.SECURITY_PATHS:
        assert cp.plan("pull_request", PUSH_PR, [f, "README.md"], []) == cp.ALL, f


def test_an_unrelated_pull_request_runs_one_placeholder_canary():
    """A pull request that leaves the security check alone runs one placeholder canary entry that scans nothing."""
    assert cp.plan("pull_request", PUSH_PR, ["scripts/check_pr_summary.py", "tests/test_checkers.py"], []) == ["none"]


def test_unreadable_changed_files_run_every_canary():
    """When the changed-file list cannot be read, every canary runs (fail-closed)."""
    assert cp.plan("pull_request", PUSH_PR, None, []) == cp.ALL


def test_a_description_edit_skips_canaries_only_when_all_passed_on_that_commit():
    """A description-only edit skips the canaries only if every one already passed on the same commit; one failure reruns all."""
    assert cp.plan("pull_request", EDIT, list(cp.SECURITY_PATHS), [OK(f"canary: {c}") for c in cp.ALL]) == ["none"]
    runs = [OK(f"canary: {c}") for c in cp.ALL[1:]] + [{"name": "canary: secret", "status": "completed", "conclusion": "failure"}]
    assert cp.plan("pull_request", EDIT, list(cp.SECURITY_PATHS), runs) == cp.ALL


def test_prior_result_is_reused_only_on_an_edit_with_a_passing_run_on_the_same_commit():
    """A check's earlier result is reused only on an `edited` event, and only when that exact check passed on this commit."""
    assert pr.hit(EDIT, "pull_request", "security", [OK("security")]) is True
    assert pr.hit(PUSH_PR, "pull_request", "security", [OK("security")]) is False      # new code: run it
    assert pr.hit(EDIT, "push", "security", [OK("security")]) is False
    for c in ("failure", "cancelled", "skipped", None):
        assert pr.hit(EDIT, "pull_request", "security", [{"name": "security", "status": "completed", "conclusion": c}]) is False
    assert pr.hit(EDIT, "pull_request", "security", [OK("security-other")]) is False


def test_merge_gate_still_needs_the_canaries_and_heavy_jobs():
    """merge-gate still needs security, the mutation check and the canaries, so a failed or skipped one still blocks."""
    needs = WF["jobs"]["merge-gate"]["needs"]
    assert {"security", "mutation-check", "canaries"} <= set(needs)
    assert WF["jobs"]["canaries"]["strategy"]["matrix"]["canary"] == "${{ fromJSON(needs.pytest.outputs.canaries) }}"


def test_a_label_change_reuses_passing_results_like_a_description_edit():
    """Adding or removing a label changes no code, so a passing result on this commit is reused, as on an edit; the kit's own CI re-runs on label events so a new type label is checked at once (ci-kit-fork #81)."""
    for action in ("labeled", "unlabeled"):
        ev = {"action": action, "pull_request": {"head": {"sha": "abc"}}}
        assert pr.hit(ev, "pull_request", "security", [OK("security")]) is True
        assert pr.hit(ev, "pull_request", "security", [{"name": "security", "status": "completed", "conclusion": "failure"}]) is False
    types = WF[True]["pull_request"]["types"] if True in WF else WF["on"]["pull_request"]["types"]
    assert {"labeled", "unlabeled"} <= set(types)


OWN = ["ubuntu-latest"]  # public repo: never a self-hosted runner by default (TrustWright T1)
# Runner classes (CI runner latency plan, Research Gate 192869). Light gate jobs ask for vars.RUNS_ON_FAST, test, scan
# and mutation jobs for vars.RUNS_ON_HEAVY. A repo variable can point a class elsewhere; on this public repo the defaults are GitHub-hosted.
FAST = {"descriptions", "otel-contract", "n8n-expressions", "pr-summary", "socket", "skips", "planned-tests", "merge-gate",
        "wiring", "fix-shape", "pre-review", "client-names"}
HEAVY = {"pytest", "mutation-check", "security", "semgrep-packs", "fix-proof", "canaries", "performance"}
CLASS_EXPR = re.compile(r"^\$\{\{ fromJSON\(vars\.(RUNS_ON_FAST|RUNS_ON_HEAVY) \|\| '(\[.*\])'\) \}\}$")


def resolve(runs_on):
    """The labels a job asks for when no repo variable is set, and its class (None for a literal list)."""
    if isinstance(runs_on, str):
        m = CLASS_EXPR.match(runs_on)
        assert m, f"runs-on {runs_on!r} is neither a label list nor the fast/heavy class expression"
        return json.loads(m.group(2)), m.group(1)
    return runs_on, None


def test_no_job_defaults_to_a_self_hosted_runner_on_the_public_repo():
    """ci-kit-public is public: a fork pull request or an issue opened by anyone must never land a job on a self-hosted
    runner, where it could run untrusted code on our machine. Every job, in every workflow, resolves to ubuntu-latest
    when no repo variable is set, for the fast and heavy class defaults alike."""
    seen = 0
    for path in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        for name, job in (yaml.safe_load(path.read_text()).get("jobs") or {}).items():
            if "runs-on" in job:
                seen += 1
                labels, _ = resolve(job["runs-on"])
                assert labels == OWN, f"{path.name}:{name} runs on {labels} by default"
    assert seen >= 15, f"only {seen} jobs were read: the workflows were not found"


def test_each_ci_job_asks_for_its_runner_class():
    """Every ci.yml job asks for the fast or heavy runner class, and light gate jobs are fast while test, scan and
    mutation jobs are heavy, so pointing RUNS_ON_FAST at a quicker pool can never move a test suite with it."""
    jobs = WF["jobs"]
    assert set(jobs) == FAST | HEAVY, sorted(set(jobs) ^ (FAST | HEAVY))
    for name, job in jobs.items():
        _, cls = resolve(job["runs-on"])
        want = "RUNS_ON_FAST" if name in FAST else "RUNS_ON_HEAVY"
        assert cls == want, f"ci.yml:{name} asks for {cls}, expected {want}"


def test_mutation_check_leaves_room_for_the_full_set_of_entries():
    """The full mutation set needs 33.5 minutes of pytest (834 entries, 2026-11-25) and went past a 45-minute limit on
    main at 6e4baa4 with no entry added, so mutation-check's limit stays at 60 minutes or more."""
    assert WF["jobs"]["mutation-check"]["timeout-minutes"] >= 60
