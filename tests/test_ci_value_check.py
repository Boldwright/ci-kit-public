"""scripts/ci_value_check.py: the numbers a CI speed change is judged by, measured from the API (cross-org CI plan
T1-0, 2026-11-30). Each docstring is the rule its test holds."""
from __future__ import annotations

import datetime as dt
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import ci_value_check as v  # noqa: E402

NOW = dt.datetime(2026, 11, 30, 18, 0, tzinfo=dt.timezone.utc)
START = NOW - dt.timedelta(days=7)


def job(name, conclusion="success", created="2026-11-30T10:00:00Z", start="2026-11-30T10:01:00Z",
        end="2026-11-30T10:10:00Z", labels=("self-hosted", "client-ci")):
    return {"name": name, "conclusion": conclusion, "created_at": created, "started_at": start, "completed_at": end,
            "labels": list(labels)}


def run(i, event="pull_request", conclusion="success", created="2026-11-30T10:00:00Z", author="Thor", msg="fix x",
        name="merge-gate", branch="feat"):
    return {"id": i, "name": name, "event": event, "conclusion": conclusion, "created_at": created, "head_branch": branch,
            "head_commit": {"author": {"name": author}, "message": msg}, "pull_requests": []}


def ev(event, label, at, actor="laackvetdd"):
    return {"event": event, "label": {"name": label}, "created_at": at, "actor": {"login": actor}}


def test_percentiles_interpolate_and_no_data_is_none_not_zero():
    """p50 of 1..4 is 2.5 and p90 interpolates; an empty list is None, so a missing number never reads as 0."""
    assert v.pct([4, 1, 3, 2], .5) == 2.5
    assert abs(v.pct([1, 2, 3, 4], .9) - 3.7) < 1e-9
    assert v.pct([], .5) is None


def test_a_bot_head_is_a_queue_update_a_merge_of_main_is_its_own_kind_and_the_rest_are_author_commits():
    """The queue's update-branch commit is authored by a bot; a person's 'Merge branch main' is a merge of main."""
    assert v.head_type(run(1, author="client-merge-queue[bot]")) == "queue"
    assert v.head_type(run(1, msg="Merge branch 'main' into feat")) == "main-merge"
    assert v.head_type(run(1, msg="Merge pull request #5 from x/y")) == "author"
    assert v.head_type(run(1)) == "author"


def test_gate_wall_runs_from_the_runs_creation_to_the_gate_jobs_completion():
    """Gate wall includes runner waits: run created 10:00, gate done 10:12 is 12 minutes; no gate job is None."""
    js = [job("pytest"), job("merge-gate", start="2026-11-30T10:11:00Z", end="2026-11-30T10:12:00Z")]
    assert v.gate_wall(run(1), js, "merge-gate") == 12.0
    assert v.gate_wall(run(1), [job("pytest")], "merge-gate") is None


def test_runner_wait_is_grouped_by_label_set_and_skipped_jobs_are_left_out():
    """Wait is job created to started per label set; a skipped job never waited for a runner."""
    jobs = {1: [job("a"), job("b", labels=("bw-gcp",), start="2026-11-30T10:05:00Z"), job("c", "skipped")]}
    w = v.waits_by_label(jobs)
    assert w["self-hosted,client-ci"] == [60.0] and w["bw-gcp"] == [300.0]


def test_the_critical_path_names_the_job_that_finished_last_before_the_gate_and_shards_count_by_their_last():
    """A sharded job is done when its last shard is; the gate and failure-summary never count as the last job."""
    js = [job("pytest", end="2026-11-30T10:07:00Z"),
          job("performance (1/2)", end="2026-11-30T10:05:00Z"), job("performance (2/2)", end="2026-11-30T10:09:00Z"),
          job("failure-summary", end="2026-11-30T10:20:00Z"), job("merge-gate", end="2026-11-30T10:21:00Z")]
    done, last = v.critical_path([run(1)], {1: js}, "merge-gate")
    assert done["performance"] == [9.0] and done["pytest"] == [7.0] and "merge-gate" not in done
    assert last == {"performance": 1}


def test_label_intervals_close_on_unlabel_and_a_label_still_on_runs_to_the_merge():
    """Each ready episode is (on, off); one still on at merge ends at the merge time."""
    evs = [ev("labeled", "ready-to-merge", "2026-11-30T08:00:00Z"), ev("unlabeled", "ready-to-merge", "2026-11-30T09:00:00Z"),
           ev("labeled", "ready-to-merge", "2026-11-30T10:00:00Z")]
    iv = v.label_intervals(evs, "ready-to-merge", "2026-11-30T10:30:00Z", NOW)
    assert [(a.hour, b.hour, b.minute) for a, b in iv] == [(8, 9, 0), (10, 10, 30)]


def test_label_to_merge_is_split_by_queue_update_and_only_a_bots_fix_label_counts_as_a_drop():
    """Label-to-merge uses the last ready label before the merge; a PR the queue updated goes in its own list; the fix
    label put on by a person is not a queue drop."""
    prs = [{"number": 1, "merged_at": "2026-11-30T11:00:00Z"}, {"number": 2, "merged_at": "2026-11-30T12:00:00Z"}]
    events = {1: [ev("labeled", "ready-to-merge", "2026-11-30T10:30:00Z"),
                  ev("labeled", "claude-fixing", "2026-11-30T10:40:00Z", actor="client-merge-queue[bot]")],
              2: [ev("labeled", "ready-to-merge", "2026-11-30T11:50:00Z"),
                  ev("labeled", "claude-fixing", "2026-11-30T11:55:00Z", actor="laackvetdd")]}
    q = v.queue_numbers(prs, events, {1}, "ready-to-merge", "claude-fixing", START, NOW)
    assert q["label_to_merge_with_update_min"] == [30.0] and q["label_to_merge_without_update_min"] == [10.0]
    assert q["drops"] == 1 and q["ready_events"] == 2 and q["merged"] == 2


def test_a_merge_gap_counts_only_while_another_pr_held_the_ready_label():
    """The gap between two merges counts toward the busy-queue gap only if a PR other than the one just merged was
    waiting at its midpoint; an idle queue's gap is not queue latency."""
    prs = [{"number": 1, "merged_at": "2026-11-30T10:00:00Z"}, {"number": 2, "merged_at": "2026-11-30T10:20:00Z"},
           {"number": 3, "merged_at": "2026-11-30T15:00:00Z"}]
    events = {1: [ev("labeled", "ready-to-merge", "2026-11-30T09:50:00Z")],
              2: [ev("labeled", "ready-to-merge", "2026-11-30T09:55:00Z")],
              3: [ev("labeled", "ready-to-merge", "2026-11-30T14:50:00Z")]}
    q = v.queue_numbers(prs, events, set(), "ready-to-merge", "claude-fixing", START, NOW)
    assert q["busy_merge_gap_min"] == [20.0]


def test_failures_are_counted_by_job_and_head_type_and_the_gates_own_jobs_are_not_failures_of_their_own():
    """A failed pytest on a queue head and a failed shard count once per run; merge-gate and failure-summary only
    report others' failures."""
    runs = [run(1, author="client-merge-queue[bot]"), run(2)]
    jobs = {1: [job("pytest", "failure"), job("merge-gate", "failure"), job("failure-summary", "failure")],
            2: [job("performance (1/2)", "failure"), job("performance (2/2)", "failure")]}
    assert v.failures(runs, jobs, "merge-gate") == {("pytest", "queue"): 1, ("performance", "author"): 1}


def test_a_push_run_is_carried_only_when_no_job_but_the_gate_and_its_reporting_ran():
    """Tree carry leaves only the gate (and its carry or reporting jobs); a push run that ran pytest re-tested."""
    assert v.carried([job("tree-carry"), job("merge-gate"), job("pytest", "skipped")], "merge-gate")
    assert not v.carried([job("pytest"), job("merge-gate")], "merge-gate")
    assert not v.carried([job("pytest", "skipped")], "merge-gate")


def test_the_summary_counts_code_runs_only_and_keeps_edit_runs_out_of_the_gate_wall():
    """Description-edit runs (scope skipped) and other workflows stay out of the gate wall; push runs on main are
    counted with their failures and runner-minutes."""
    gate = job("merge-gate", start="2026-11-30T10:09:00Z", end="2026-11-30T10:10:00Z")
    runs = [run(1), run(2), run(3, event="push", branch="main"), run(4, name="infra")]
    jobs = {1: [job("scope"), job("pytest"), gate],
            2: [job("scope", "skipped"), job("pr-summary"), gate],
            3: [job("pytest"), gate], 4: [job("plan")]}
    s = v.summarize(runs, jobs, "merge-gate", "merge-gate", {})
    assert s["code_runs"] == 1 and s["gate_wall_p50_min"] == 10.0
    assert s["push_runs"] == 1 and s["push_carried"] == 0 and s["push_runner_min"] == 10.0
    assert s["label_to_merge_update_p50_min"] is None


def test_the_report_names_each_measure_and_says_none_when_nothing_failed():
    """The markdown has the headline table, the runner wait table and the critical path; no failure is 'none'."""
    head = v.summarize([run(1)], {1: [job("scope"), job("merge-gate")]}, "merge-gate", "merge-gate", {})
    out = v.report("o/r", 7, head, {"pytest": [7.0]}, v.collections.Counter({"pytest": 1}), v.collections.Counter())
    assert "Gate wall p50 / p90, code runs" in out and "Runner wait" in out and "| pytest | 7.0 | 1 |" in out
    assert "| none | | |" in out
