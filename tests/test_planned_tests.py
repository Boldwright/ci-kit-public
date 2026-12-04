"""Planned tests (Research Gate 70342): what a pull request did not test is owed by an open, dated issue.

  1. pr-summary: the report's "Not tested" section, each item linking an open planned-test issue of this repository
     whose due date has not passed (check_pr_summary.untested_problems), or "Nothing" and why.
  2. The weekly planned-tests check: every open planned-test issue has a due date that has not passed
     (check_planned_tests.py).
  3. Wiring: the action step, ci-kit's own weekly job, the job token's issues: read, and the PR template.
"""
import datetime
import pathlib
import re
import sys

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_planned_tests as cpt  # noqa: E402
import check_pr_summary as cps  # noqa: E402

REPO = "Boldwright/ci-kit"
TODAY = datetime.date(2026, 10, 31)
GOOD_ISSUE = {"number": 18, "state": "open", "labels": [{"name": "planned-test"}],
              "title": "a week of Actions minutes", "body": "**Due: 2026-11-06**\n**What:** billed minutes per repo."}


def body(not_tested: str) -> str:
    return f"## Storage\nStores nothing new in any table, file or bucket anywhere.\n\n## Not tested\n{not_tested}\n"


def fetcher(issues: dict, calls: list | None = None):
    """GitHub API stand-in: repos/OWNER/REPO/issues/N returns issues[N]; a missing N raises like a 404."""
    def fetch(path):
        if calls is not None:
            calls.append(path)
        n = int(path.rsplit("/", 1)[1])
        if n not in issues:
            raise RuntimeError("404")
        return issues[n]
    return fetch


# ── 1. pr-summary: "Not tested" ─────────────────────────────────────────────

def test_not_tested_is_a_required_report_section():
    """A description whose report has no "Not tested" section fails, like any other missing report section."""
    assert "Not tested" in cps.REPORT_SECTIONS
    assert any('no "Not tested" section' in p for p in cps.report_problems("## Storage\nNothing new.\n"))


def test_an_item_linking_an_open_dated_planned_test_issue_passes():
    """An untested item that links an open issue labelled planned-test, due on or after today, passes."""
    b = body("- Billed minutes over a real week, only measurable after merge (#18).")
    assert cps.untested_problems(b, REPO, fetcher({18: GOOD_ISSUE}), TODAY) == []


def test_this_repositorys_issue_url_counts_as_a_link():
    """The full issue URL of this repository is read the same as #N."""
    b = body(f"- Billed minutes over a week: https://github.com/{REPO}/issues/18")
    assert cps.untested_problems(b, REPO, fetcher({18: GOOD_ISSUE}), TODAY) == []


def test_an_item_with_no_issue_link_fails_even_offline():
    """An untested item with no issue link fails, also in the offline --body mode where nothing is looked up."""
    b = body("- The live webhook after publish, checked by hand later.")
    out = cps.untested_problems(b, REPO, None, TODAY)
    assert len(out) == 1 and "item 1 links no planned-test issue" in out[0]


def test_every_item_is_checked_not_only_the_first():
    """Each untested item needs its own link, so one linked item cannot carry an unlinked one past the check."""
    b = body("- Billed minutes over a week (#18).\n- The live webhook after publish, checked by hand later.")
    out = cps.untested_problems(b, REPO, fetcher({18: GOOD_ISSUE}), TODAY)
    assert len(out) == 1 and "item 2" in out[0]


@pytest.mark.parametrize("change, why", [
    ({"state": "closed"}, "#18 is closed"),
    ({"labels": [{"name": "bug"}]}, "#18 has no planned-test label"),
    ({"body": "No date written down here."}, "#18 has no Due: YYYY-MM-DD line"),
    ({"body": "**Due: 2026-10-30**"}, "#18 is overdue (due 2026-10-30)"),
    ({"body": "**Due: 2026-13-45**"}, "#18 has no Due: YYYY-MM-DD line"),
    ({"pull_request": {"url": "x"}}, "#18 is a pull request, not an issue"),
])
def test_a_link_that_is_not_an_open_dated_planned_test_issue_fails(change, why):
    """A closed issue, one without the planned-test label, one with no real due date or a past one, or a pull request does not hold the promise."""
    b = body("- Billed minutes over a week (#18).")
    out = cps.untested_problems(b, REPO, fetcher({18: {**GOOD_ISSUE, **change}}), TODAY)
    assert len(out) == 1 and why in out[0]


def test_a_due_date_of_today_is_not_yet_overdue():
    """An issue due today still passes; it is late from tomorrow."""
    b = body("- Billed minutes over a week (#18).")
    assert cps.untested_problems(b, REPO, fetcher({18: {**GOOD_ISSUE, "body": "Due: 2026-10-31"}}), TODAY) == []


def test_an_issue_that_cannot_be_looked_up_fails_closed():
    """A linked issue the API cannot return (missing, no access, network) fails rather than passing unverified."""
    out = cps.untested_problems(body("- Billed minutes over a week (#99)."), REPO, fetcher({}), TODAY)
    assert len(out) == 1 and "#99 could not be looked up" in out[0]


def test_another_repositorys_issue_is_refused_and_not_fetched():
    """An issue in another repository is refused without a lookup, so the planned test lives where the weekly check sees it."""
    calls = []
    b = body("- Parity target from Kevin: https://github.com/Boldwright/obi-trading/issues/21")
    out = cps.untested_problems(b, REPO, fetcher({21: GOOD_ISSUE}, calls), TODAY)
    assert len(out) == 1 and "is in Boldwright/obi-trading, not Boldwright/ci-kit" in out[0] and calls == []


def test_one_good_link_among_several_refs_in_an_item_is_enough():
    """An item may mention the PR it came from (#17) as long as one of its links is an open, dated planned-test issue."""
    issues = {17: {**GOOD_ISSUE, "number": 17, "pull_request": {"url": "x"}}, 18: GOOD_ISSUE}
    assert cps.untested_problems(body("- Minutes after ci-kit #17 merges (#18)."), REPO, fetcher(issues), TODAY) == []


def test_nothing_untested_needs_a_reason():
    """With no item the section must say "Nothing" and why; a bare "None." or unrelated prose fails."""
    assert cps.untested_problems(body("Nothing: the whole change runs end to end in this PR's tests."), REPO, None, TODAY) == []
    assert "lists no item" in cps.untested_problems(body("None."), REPO, None, TODAY)[0]
    assert "lists no item" in cps.untested_problems(body("We think everything here is probably fine overall."), REPO, None, TODAY)[0]


def test_html_entities_and_cross_repo_shorthand_are_not_issue_links():
    """"&#38;" and "repo#5" are not read as this repository's issue #38 or #5, so an item cannot pass on an entity."""
    assert cps.ISSUE_REF.findall("fish &#38; chips, other#5") == []


def test_pr_summary_runs_the_not_tested_check_with_the_github_lookup():
    """pr-summary adds untested_problems to its findings and passes it the GitHub API outside --body mode, and the local read with --body --repo (ci-kit #145)."""
    src = (ROOT / "scripts" / "check_pr_summary.py").read_text()
    assert "    bad += untested_problems(body, repo or floor_repo, fetch or floor_fetch)" in src
    assert 'repo, fetch = os.environ.get("GITHUB_REPOSITORY", ""), github_fetch' in src


def _run(jobs):
    """API stand-in for a failed PR run (pr-summary not yet linked) with the given job conclusions."""
    def fetch(path):
        if path.endswith("/jobs?per_page=100"):
            return {"jobs": [{"name": n, "conclusion": c} for n, c in jobs.items()]}
        return {"head_branch": "feat", "status": "completed", "conclusion": "failure"}
    return fetch


RUN = "https://github.com/Boldwright/ci-kit/actions/runs/41154287277"


def test_a_pr_run_with_the_weekly_job_skipped_can_be_linked():
    """A pull request's run skips the weekly planned-tests job by design, and that run still proves the change was tested."""
    jobs = {"pytest": "success", "planned-tests": "skipped", "pr-summary": "failure", "merge-gate": "failure"}
    assert cps.run_problems([RUN], REPO, "feat", _run(jobs)) == []


@pytest.mark.parametrize("jobs", [
    {"pytest": "skipped", "planned-tests": "skipped", "pr-summary": "failure"},
    {"pytest": "success", "security": "skipped", "planned-tests": "skipped", "pr-summary": "failure"},
    {"pytest": "success", "planned-tests": "failure", "pr-summary": "failure"},
    {"planned-tests": "skipped", "pr-summary": "failure", "merge-gate": "failure"},
])
def test_only_the_weekly_job_may_be_skipped_and_only_skipped(jobs):
    """Another skipped job, a failed planned-tests job, or a run with nothing but the weekly job and the summary is still refused."""
    out = cps.run_problems([RUN], REPO, "feat", _run(jobs))
    assert len(out) == 1 and "did not pass" in out[0]


# ── 2. weekly planned-tests check ───────────────────────────────────────────

def pages(*batches):
    """API stand-in for the issue list: page N returns batches[N-1]."""
    def fetch(path):
        assert "labels=planned-test" in path and "state=open" in path
        n = int(re.search(r"page=(\d+)$", path).group(1))
        return batches[n - 1] if n <= len(batches) else []
    return fetch


def test_open_planned_tests_inside_their_dates_pass(monkeypatch, capsys):
    """The weekly check passes when every open planned-test issue is due today or later, and says how many it read."""
    monkeypatch.setenv("GITHUB_REPOSITORY", REPO)
    assert cpt.main(pages([GOOD_ISSUE]), TODAY) == 0
    assert "1 of 1 open planned-test issues are inside their due date" in capsys.readouterr().out


@pytest.mark.parametrize("issue_body, why", [
    ("**Due: 2026-10-24**", "overdue by 7 days (due 2026-10-24)"),
    ("When we get to it.", "no Due: YYYY-MM-DD line"),
])
def test_an_overdue_or_undated_planned_test_fails_the_weekly_run(issue_body, why, monkeypatch, capsys):
    """A planned-test issue past its due date, or with none, fails the weekly run and is named on its page."""
    monkeypatch.setenv("GITHUB_REPOSITORY", REPO)
    assert cpt.main(pages([GOOD_ISSUE, {**GOOD_ISSUE, "number": 21, "body": issue_body}]), TODAY) == 1
    out = capsys.readouterr().out
    assert f"#21 a week of Actions minutes: {why}" in out and "#18" not in out.split("\n", 2)[2]


def test_every_page_of_issues_is_read():
    """Issues past the first page of 100 are still checked, so a busy repository cannot hide a late promise."""
    full = [{**GOOD_ISSUE, "number": n} for n in range(100)]
    late = {**GOOD_ISSUE, "number": 500, "body": "Due: 2026-01-01"}
    issues = cpt.open_planned(pages(full, [late]), REPO)
    assert len(issues) == 101 and cpt.problems(issues, TODAY)[0].startswith("#500 ")


def test_pull_requests_in_the_issue_list_are_ignored():
    """The issues API also returns pull requests; a labelled pull request is not a planned test and is not counted."""
    assert cpt.open_planned(pages([{**GOOD_ISSUE, "pull_request": {"url": "x"}}]), REPO) == []


def test_an_unreadable_issue_list_fails_closed(monkeypatch, capsys):
    """When the issues cannot be listed the weekly run fails, because an unread list proves nothing."""
    monkeypatch.setenv("GITHUB_REPOSITORY", REPO)

    def broken(path):
        raise RuntimeError("no GH_TOKEN")
    assert cpt.main(broken, TODAY) == 1
    assert "could not list open planned-test issues" in capsys.readouterr().out


# ── 3. wiring ───────────────────────────────────────────────────────────────

ACTION = yaml.safe_load((ROOT / "action.yml").read_text())
CI = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())


def test_the_action_runs_the_weekly_check_with_the_job_token():
    """check: planned-tests runs check_planned_tests.py from the pinned kit with the job token, and its result goes to the run page."""
    step = next(s for s in ACTION["runs"]["steps"] if s.get("if") == "inputs.check == 'planned-tests'")
    assert '"$KIT/scripts/check_planned_tests.py"' in step["run"] and "GITHUB_STEP_SUMMARY" in step["run"]
    assert step["env"]["GH_TOKEN"] == "${{ inputs.github-token }}" and step["env"]["KIT"] == "${{ github.action_path }}"


def test_ci_kits_own_planned_tests_job_runs_weekly_with_issues_read():
    """ci-kit runs its own planned-tests job on the Monday schedule and on demand, reading issues and nothing more."""
    job = CI["jobs"]["planned-tests"]
    assert job["if"] == "github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'"
    assert job["permissions"] == {"contents": "read", "issues": "read"}
    assert any(s.get("with", {}).get("check") == "planned-tests" for s in job["steps"])
    assert CI[True]["schedule"]   # PyYAML reads the "on" key as True


def test_pr_summary_job_can_read_the_linked_issues():
    """ci-kit's pr-summary job token has issues: read, so the linked planned-test issues can be looked up."""
    assert CI["jobs"]["pr-summary"]["permissions"].get("issues") == "read"


def test_the_pr_template_asks_for_not_tested_with_issue_links():
    """The PR template carries the Not tested section and says each item links an open planned-test issue with a due date."""
    t = (ROOT / ".github" / "pull_request_template.md").read_text()
    assert "### 8. Not tested" in t and "planned-test" in t and "Due: YYYY-MM-DD" in t
