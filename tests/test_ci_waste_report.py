"""scripts/ci_waste_report.py: where a repo's CI time goes and how long PRs wait on a fixer, measured, never estimated
(client-a-platform audit 2026-11-30). Each docstring is the rule its test holds."""
from __future__ import annotations

import datetime as dt
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import ci_waste_report as w  # noqa: E402

NOW = dt.datetime(2026, 11, 30, 18, 0, tzinfo=dt.timezone.utc)


def job(name, conclusion="success", start="2026-11-30T10:00:00Z", end="2026-11-30T10:10:00Z"):
    return {"name": name, "conclusion": conclusion, "started_at": start, "completed_at": end}


def test_a_skipped_or_unfinished_job_costs_no_minutes():
    """Minutes come from a job's own start and end; a skipped job or one with no end counts 0."""
    assert w.minutes(job("pytest")) == 10.0
    assert w.minutes(job("pytest", "skipped")) == 0.0 and w.minutes({**job("x"), "completed_at": None}) == 0.0


def test_the_gates_pull_request_runs_split_into_code_and_description_edit_runs():
    """A gate run whose scope job ran is a code run; one whose scope was skipped, or with no scope job and only the
    reporting jobs run, is a description-edit run. Other workflows keep their plain kind."""
    pr = {"name": "merge-gate", "event": "pull_request"}
    assert w.run_kind(pr, [job("scope"), job("pytest")], "merge-gate") == "merge-gate pull_request:code"
    assert w.run_kind(pr, [job("scope", "skipped"), job("pr-summary")], "merge-gate") == "merge-gate pull_request:edit"
    assert w.run_kind({"name": "ci", "event": "pull_request"}, [job("pr-summary"), job("merge-gate")], "ci") == "ci pull_request:edit"
    assert w.run_kind({"name": "infra", "event": "push"}, [job("plan")], "merge-gate") == "infra push"


def test_runner_minutes_add_up_per_kind_and_unread_runs_are_left_out():
    """Each kind sums its runs' job minutes; a run whose jobs could not be read is left out, never guessed."""
    runs = [{"id": 1, "name": "merge-gate", "event": "push"}, {"id": 2, "name": "merge-gate", "event": "push"},
            {"id": 3, "name": "merge-gate", "event": "push"}]
    got = w.minutes_by_kind(runs, {1: [job("a"), job("b")], 2: [job("a")], 3: None}, "merge-gate")
    assert got == {"merge-gate push": (2, 30.0)}


def test_label_episodes_measure_each_time_on_and_how_it_ended():
    """Each time the label went on is one episode: hours until it came off (with who took it off), until the PR closed,
    or until now when it is still on. Other labels never count."""
    ev = [{"event": "labeled", "label": {"name": "claude-fixing"}, "created_at": "2026-11-30T10:00:00Z"},
          {"event": "unlabeled", "label": {"name": "claude-fixing"}, "created_at": "2026-11-30T12:00:00Z", "actor": {"login": "thor"}},
          {"event": "labeled", "label": {"name": "other"}, "created_at": "2026-11-30T12:30:00Z"},
          {"event": "labeled", "label": {"name": "claude-fixing"}, "created_at": "2026-11-30T15:00:00Z"}]
    assert w.episodes(ev, "claude-fixing", None, NOW) == [(2.0, "removed by thor"), (3.0, "still on")]
    assert w.episodes(ev, "claude-fixing", "2026-11-30T16:00:00Z", NOW)[-1] == (1.0, "closed with it on")


def test_the_report_states_the_identical_tree_share_and_the_episode_spread():
    """The report names how many sampled push runs re-tested an identical tree, the runner-minute shares, and the
    label's median, p90 and max hours."""
    runs = [{"id": 1, "name": "merge-gate", "event": "push", "conclusion": "success"}]
    md = w.report("o/r", 14, runs, {1: [job("a")]}, "merge-gate", [("s1", True), ("s2", False)],
                  [(5, 1.0, "removed by thor"), (6, 3.0, "still on")], "claude-fixing")
    assert "1 of 2 sampled merge-gate push runs re-tested a tree identical" in md
    assert "| merge-gate push | 1 | 10 | 100.0% |" in md
    assert "median 2.0, p90 3.0, max 3.0" in md and "| still on | 1 |" in md


def test_a_quiet_repo_says_so_instead_of_dividing_by_zero():
    """No push runs and no episodes: the report says so plainly."""
    md = w.report("o/r", 14, [], {}, "merge-gate", [], [], "claude-fixing")
    assert "No merge-gate push run on main" in md and "was not put on any PR" in md
