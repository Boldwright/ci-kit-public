"""scripts/tree_carry.py (ported from client-a-platform tools/tree_carry.py): main's push run reuses the PR's results only when it would re-test the same tree (audit
2026-11-30, Research Gate 274189). Each docstring is the rule its test holds."""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import tree_carry as tc  # noqa: E402

PR_HEAD, BASE = "b" * 40, "a" * 40
TREE = "t" * 40


def job(name, conclusion="success"):
    return {"name": name, "conclusion": conclusion}


CODE_JOBS = [job("scope"), job("pytest"), job("runner-tests (1/6)"), job("runner-tests (2/6)"), job("mutation-check (1)"),
             job("descriptions"), job("skips"), job("otel-contract"), job("guardrails"), job("performance (1/6)"),
             job("fix-proof"), job("socket"), job("pr-summary"), job("merge-gate"), job("carry", "skipped")]
EDIT_JOBS = [job("scope", "skipped"), job("pytest", "skipped"), job("pr-summary"), job("merge-gate")]


def run(rid, conclusion="success", created="2026-11-30T17:00:00Z", event="pull_request", head=PR_HEAD):
    return {"id": rid, "name": "merge-gate", "head_sha": head, "event": event, "status": "completed",
            "conclusion": conclusion, "created_at": created, "html_url": f"https://example.test/runs/{rid}"}


def jobs_by(mapping):
    return lambda r: mapping.get(r["id"])


def test_an_identical_tree_whose_pr_code_run_passed_is_carried_with_that_runs_results():
    """A two-parent merge whose tree is the PR head's tree, where the PR's code run passed: carried, and the results
    merge-gate judges are that run's own job results, matrix legs folded per needs name."""
    carried, why, results = tc.decide([BASE, PR_HEAD], TREE, TREE, [run(1)], jobs_by({1: CODE_JOBS}))
    assert carried and "passed" in why
    assert results["pytest"] == {"result": "success"} and results["runner-tests"] == {"result": "success"}
    assert set(results) == set(tc.NEEDS)


def test_a_different_tree_runs_the_whole_gate():
    """A merge whose tree is not the tested head's (main moved after the run, or a merge that changed files) is never
    carried: that tree was never tested."""
    assert tc.decide([BASE, PR_HEAD], TREE, "u" * 40, [run(1)], jobs_by({1: CODE_JOBS}))[0] is False


def test_a_commit_that_is_not_a_two_parent_merge_runs_the_whole_gate():
    """A direct push or a squash (one parent) has no tested PR head to carry from."""
    assert tc.decide([BASE], TREE, None, [], jobs_by({}))[0] is False


def test_a_failed_pr_code_run_is_never_carried():
    """The newest code run on the PR head failed: the gate runs in full, never borrowing a red result."""
    assert tc.decide([BASE, PR_HEAD], TREE, TREE, [run(1, "failure")], jobs_by({1: CODE_JOBS}))[0] is False


def test_a_description_edit_run_is_skipped_to_reach_the_code_run_behind_it():
    """The newest run on the head is a description-edit run (code jobs skipped). The carry reads the code run behind
    it, so the results are real test results, never an edit run's skips."""
    runs = [run(1, created="2026-11-30T17:00:00Z"), run(2, created="2026-11-30T17:30:00Z")]
    carried, _, results = tc.decide([BASE, PR_HEAD], TREE, TREE, runs, jobs_by({1: CODE_JOBS, 2: EDIT_JOBS}))
    assert carried and results["pytest"] == {"result": "success"}


def test_only_edit_runs_on_the_head_runs_the_whole_gate():
    """With no code run on the head, nothing proves the tree: full run."""
    assert tc.decide([BASE, PR_HEAD], TREE, TREE, [run(2)], jobs_by({2: EDIT_JOBS}))[0] is False


def test_unreadable_jobs_run_the_whole_gate():
    """Jobs that cannot be read fail closed: the whole gate runs."""
    assert tc.decide([BASE, PR_HEAD], TREE, TREE, [run(1)], lambda r: None)[0] is False


def test_a_push_run_or_another_heads_run_never_counts():
    """Only a completed pull_request run of merge-gate on the PR head itself is evidence."""
    runs = [run(1, event="push"), run(3, head="c" * 40)]
    assert tc.decide([BASE, PR_HEAD], TREE, TREE, runs, jobs_by({1: CODE_JOBS, 3: CODE_JOBS}))[0] is False


def test_main_prints_the_three_outputs_and_fails_closed_on_any_error(capsys):
    """main() always prints carried, why and results for $GITHUB_OUTPUT. A git or API error prints carried=false."""
    def git(*a):
        if a[0] == "rev-list":
            return f"m {BASE} {PR_HEAD}"
        return TREE

    def api(path):
        if path.endswith("/jobs?per_page=100"):
            return {"jobs": CODE_JOBS}
        return {"workflow_runs": [run(1)]}
    tc.main(["--repo", "o/r", "--sha", "m"], git=git, api=api)
    out = dict(line.split("=", 1) for line in capsys.readouterr().out.splitlines())
    assert out["carried"] == "true" and json.loads(out["results"])["pytest"] == {"result": "success"}

    def broken(*a):
        raise RuntimeError("git failed")
    tc.main(["--repo", "o/r", "--sha", "m"], git=broken, api=api)
    out = dict(line.split("=", 1) for line in capsys.readouterr().out.splitlines())
    assert out["carried"] == "false" and out["results"] == "{}"



# The performance carry (perf-plan): a merge of main onto a head whose performance already passed is not timed again.

PREV = "p" * 40
MAIN_TIP = "m" * 40


def test_a_queue_update_onto_a_head_whose_performance_passed_is_not_timed_again():
    """The head is a merge of main whose first parent (the PR head before it) passed performance in its code run: the
    timing is carried, so a second base-against-head run cannot drop the PR on runner noise."""
    carried, why = tc.decide_perf("Merge branch 'main' into feat/x", [PREV, MAIN_TIP], [run(1, head=PREV)],
                                  jobs_by({1: CODE_JOBS}))
    assert carried and PREV[:7] in why


def test_a_head_that_is_not_a_merge_of_main_is_always_timed():
    """An author's own commit changes the PR: its performance is measured, whatever ran before."""
    assert tc.decide_perf("Speed up the reader", [PREV], [run(1, head=PREV)], jobs_by({1: CODE_JOBS}))[0] is False
    assert tc.decide_perf("Merge branch 'feat/y' into feat/x", [PREV, MAIN_TIP], [run(1, head=PREV)],
                          jobs_by({1: CODE_JOBS}))[0] is False


def test_a_previous_head_whose_performance_failed_or_never_ran_is_timed():
    """No passed performance on the head before (failed, or only an edit run there): measure."""
    failed = [j if not j["name"].startswith("performance") else job(j["name"], "failure") for j in CODE_JOBS]
    assert tc.decide_perf("Merge branch 'main' into x", [PREV, MAIN_TIP], [run(1, head=PREV)], jobs_by({1: failed}))[0] is False
    assert tc.decide_perf("Merge branch 'main' into x", [PREV, MAIN_TIP], [run(2, head=PREV)], jobs_by({2: EDIT_JOBS}))[0] is False
    assert tc.decide_perf("Merge branch 'main' into x", [PREV, MAIN_TIP], [run(1, head=PREV)], lambda r: None)[0] is False


def test_perf_mode_prints_carried_from_the_api_and_measures_on_any_error(capsys):
    """--perf reads the head commit from the API (perf-plan checks out GitHub's test merge, not the head) and prints
    carried=false on any error."""
    def api(path):
        if "/commits/" in path:
            return {"parents": [{"sha": PREV}, {"sha": MAIN_TIP}], "commit": {"message": "Merge branch 'main' into x"}}
        if path.endswith("/jobs?per_page=100"):
            return {"jobs": CODE_JOBS}
        return {"workflow_runs": [run(1, head=PREV)]}
    tc.main(["--perf", "--repo", "o/r", "--sha", "h"], api=api)
    assert "carried=true" in capsys.readouterr().out

    def broken(path):
        raise RuntimeError("HTTP 502")
    tc.main(["--perf", "--repo", "o/r", "--sha", "h"], api=broken)
    assert "carried=false" in capsys.readouterr().out


def test_a_repo_passes_its_own_gate_name_and_needs(capsys):
    """--gate and --needs make the carry fit any repo: the runs of the named gate are read and only the named needs
    keys are carried."""
    runs = [{**run(1), "name": "ci"}]

    def git(*a):
        return f"m {BASE} {PR_HEAD}" if a[0] == "rev-list" else TREE

    def api(path):
        return {"jobs": CODE_JOBS} if path.endswith("/jobs?per_page=100") else {"workflow_runs": runs}
    tc.main(["--repo", "o/r", "--sha", "m", "--gate", "ci", "--needs", "scope pytest"], git=git, api=api)
    out = dict(line.split("=", 1) for line in capsys.readouterr().out.splitlines())
    assert out["carried"] == "true" and json.loads(out["results"]) == {"scope": {"result": "success"},
                                                                       "pytest": {"result": "success"}}
    tc.GATE, tc.NEEDS = "merge-gate", tc.NEEDS_DEFAULT


def test_a_repo_whose_gate_has_no_scope_job_names_the_job_every_code_run_runs(capsys):
    """consumer-repo's gate workflow `pr` has no `scope` job; with --code-job plan its passed run is a code run and is
    carried. Without it the same run is not taken for a code run, so nothing is carried."""
    jobs = [job("plan"), job("check (site)"), job("site-gate"), job("gate")]
    runs = [{**run(1), "name": "pr"}]

    def git(*a):
        return f"m {BASE} {PR_HEAD}" if a[0] == "rev-list" else TREE

    def api(path):
        return {"jobs": jobs} if path.endswith("/jobs?per_page=100") else {"workflow_runs": runs}
    tc.main(["--repo", "o/r", "--sha", "m", "--gate", "pr", "--needs", "plan check site-gate", "--code-job", "plan"],
            git=git, api=api)
    out = dict(line.split("=", 1) for line in capsys.readouterr().out.splitlines())
    assert out["carried"] == "true" and json.loads(out["results"]) == {
        "plan": {"result": "success"}, "check": {"result": "success"}, "site-gate": {"result": "success"}}
    tc.main(["--repo", "o/r", "--sha", "m", "--gate", "pr", "--needs", "plan"], git=git, api=api)
    assert "carried=false" in capsys.readouterr().out
    tc.GATE, tc.NEEDS, tc.CODE_JOB = "merge-gate", tc.NEEDS_DEFAULT, "scope"
