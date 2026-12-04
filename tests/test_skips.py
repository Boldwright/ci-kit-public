"""Skipped tests: a test that skips in CI needs a dated, written, issue-tracked exemption in ci-skips.toml.

Ported from client-a/ci-kit-fork tests/test_checkers.py (skips, and tracked exemptions from ci-kit-fork #8,
Research Gate 68174). Closes Boldwright/ci-kit #11. Every junit file and exemption here is synthetic.
"""
import json
import pathlib
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_skips as cks  # noqa: E402
import exemptions  # noqa: E402

ACTION = ROOT / "action.yml"


TODAY = __import__("datetime").date(2026, 10, 28)


def _tracker(state="open"):
    """A stand-in for exemptions.github_tracker: every exemption has issue #9 in the given state."""
    seen = []

    def tracker(kind, key, entry):
        seen.append((kind, key))
        return {"number": 9, "state": state, "url": "https://github.com/o/r/issues/9", "created": False}
    tracker.seen = seen
    return tracker


def _junit(tmp_path, cases):
    """cases: [(name, 'pass' | 'skip')] under tests.test_t."""
    body = "".join(f'<testcase classname="tests.test_t" name="{n}">'
                   + ('<skipped message="TEST_DATABASE_URL not set"/>' if st == "skip" else "") + "</testcase>"
                   for n, st in cases)
    f = tmp_path / "junit.xml"
    f.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    return str(f)


def test_a_run_with_no_skips_passes(tmp_path):
    """A run where every test ran and none skipped has no skip problems."""
    problems, report = cks.check(tmp_path, _junit(tmp_path, [("test_a", "pass"), ("test_b", "pass")]), TODAY)
    assert problems == [] and "✅ no unexplained skips" in report


def test_a_database_test_skipped_for_want_of_postgres_fails(tmp_path):
    """A test that skips because CI gave it no database fails the gate, the way a whole database suite once skipped in a Client A repo while CI stayed green."""
    problems, _ = cks.check(tmp_path, _junit(tmp_path, [("test_a", "pass"), ("test_db", "skip")]), TODAY)
    assert len(problems) == 1 and "tests/test_t.py::test_db skipped in CI (TEST_DATABASE_URL not set)" in problems[0]


def test_a_listed_skip_with_a_reason_and_future_expiry_passes(tmp_path):
    """A skip listed in ci-skips.toml with a full-sentence reason and a future expiry is allowed and shown in the report."""
    (tmp_path / "ci-skips.toml").write_text('[[skip]]\ntest = "tests/test_t.py::test_db"\n'
                                            'reason = "needs the VM database, covered by the nightly VM run"\nexpires = 2026-11-05\n')
    problems, report = cks.check(tmp_path, _junit(tmp_path, [("test_a", "pass"), ("test_db", "skip")]), TODAY, _tracker())
    assert problems == [] and any("until 2026-11-05" in r for r in report) and any("[#9]" in r for r in report)


def test_an_expired_exemption_fails(tmp_path):
    """An exemption whose expiry date has passed fails, so a temporary skip cannot become permanent."""
    (tmp_path / "ci-skips.toml").write_text('[[skip]]\ntest = "tests/test_t.py::test_db"\n'
                                            'reason = "needs the VM database, covered by the nightly VM run"\nexpires = 2026-10-01\n')
    problems, _ = cks.check(tmp_path, _junit(tmp_path, [("test_a", "pass"), ("test_db", "skip")]), TODAY, _tracker())
    assert len(problems) == 1 and problems[0].startswith("ci-skips.toml tests/test_t.py::test_db: expired 2026-10-01")


def test_a_one_word_skip_reason_fails(tmp_path):
    """An exemption with a reason under five words fails: the reason must explain why the test may skip."""
    (tmp_path / "ci-skips.toml").write_text('[[skip]]\ntest = "tests/test_t.py::test_db"\nreason = "flaky"\nexpires = 2026-11-05\n')
    problems, _ = cks.check(tmp_path, _junit(tmp_path, [("test_db", "skip")]), TODAY, _tracker())
    assert problems == ["ci-skips.toml tests/test_t.py::test_db: the reason must say in a sentence why it may skip"]


def test_a_stale_exemption_fails(tmp_path):
    """An exemption for a test that now runs fails, so stale entries cannot quietly cover a future skip."""
    (tmp_path / "ci-skips.toml").write_text('[[skip]]\ntest = "tests/test_t.py::test_db"\n'
                                            'reason = "needs the VM database, covered by the nightly VM run"\nexpires = 2026-11-05\n')
    problems, _ = cks.check(tmp_path, _junit(tmp_path, [("test_db", "pass")]), TODAY, _tracker())
    assert problems == ["ci-skips.toml tests/test_t.py::test_db: no longer skipped, remove the entry"]


# ── tracked, time-boxed exemptions (exemptions.py; ci-kit-fork #8, Research Gate 68174) ──

SKIP_ENTRY = '[[skip]]\ntest = "tests/test_t.py::test_db"\nreason = "needs the VM database, covered by the nightly VM run"\nexpires = {exp}\n'


def test_a_skip_exemption_more_than_14_days_out_fails(tmp_path):
    """A skip exemption that runs more than 14 days out fails, so every skip is re-read at least every two weeks."""
    (tmp_path / "ci-skips.toml").write_text(SKIP_ENTRY.format(exp="2026-11-12"))
    problems, _ = cks.check(tmp_path, _junit(tmp_path, [("test_db", "skip")]), TODAY, _tracker())
    assert len(problems) == 1 and "more than 14 days out" in problems[0]


def test_a_skip_exemption_exactly_14_days_out_passes(tmp_path):
    """The cap is 14 days inclusive: an exemption expiring two weeks from today is still allowed."""
    (tmp_path / "ci-skips.toml").write_text(SKIP_ENTRY.format(exp="2026-11-11"))
    problems, _ = cks.check(tmp_path, _junit(tmp_path, [("test_db", "skip")]), TODAY, _tracker())
    assert problems == []


def test_a_skip_exemption_with_no_issue_tracker_fails(tmp_path):
    """Without a way to find or open its GitHub issue (no GH_TOKEN or no issues: write), a skip exemption fails: untracked exemptions are how skips become permanent."""
    (tmp_path / "ci-skips.toml").write_text(SKIP_ENTRY.format(exp="2026-11-05"))
    problems, _ = cks.check(tmp_path, _junit(tmp_path, [("test_db", "skip")]), TODAY)
    assert len(problems) == 1 and "no issue tracker" in problems[0]


def test_a_skip_exemption_whose_issue_was_closed_fails(tmp_path):
    """Closing the tracking issue means the work is done, so a closed issue with the entry still listed fails."""
    (tmp_path / "ci-skips.toml").write_text(SKIP_ENTRY.format(exp="2026-11-05"))
    problems, _ = cks.check(tmp_path, _junit(tmp_path, [("test_db", "skip")]), TODAY, _tracker("closed"))
    assert len(problems) == 1 and "issue #9 is closed" in problems[0]


def test_a_tracker_error_fails_the_skip_exemption(tmp_path):
    """If the issue cannot be found or opened (the API refuses), the exemption is untracked and fails."""
    (tmp_path / "ci-skips.toml").write_text(SKIP_ENTRY.format(exp="2026-11-05"))

    def broken(kind, key, entry):
        raise PermissionError("issues: write missing")
    problems, _ = cks.check(tmp_path, _junit(tmp_path, [("test_db", "skip")]), TODAY, broken)
    assert len(problems) == 1 and "could not be found or opened (PermissionError)" in problems[0]


def test_skip_exemptions_print_first_with_their_issue(tmp_path):
    """Every skip exemption is printed at the top of the Summary page with its expiry, issue and reason, and is tracked under its test id."""
    (tmp_path / "ci-skips.toml").write_text(SKIP_ENTRY.format(exp="2026-11-05"))
    t = _tracker()
    _, report = cks.check(tmp_path, _junit(tmp_path, [("test_db", "skip")]), TODAY, t)
    assert report[0].startswith("## ⚠️ Skip exemptions") and t.seen == [("skip", "tests/test_t.py::test_db")]


def test_a_run_where_no_test_ran_fails(tmp_path):
    """An empty junit.xml fails: a gate that checked nothing is not a pass."""
    problems, _ = cks.check(tmp_path, _junit(tmp_path, []), TODAY)
    assert problems == ["no test ran in this job: a gate that checked nothing is not a pass"]


def test_the_skips_check_runs_the_checker_on_this_runs_junit():
    """The skips step downloads this run's junit artifact and runs check_skips.py on it, and fails when no junit artifact is named instead of passing with nothing checked."""
    act = yaml.safe_load(ACTION.read_text())
    [step] = [s for s in act["runs"]["steps"] if s.get("name", "").startswith("No test skipped without")]
    assert 'python "$KIT/scripts/check_skips.py" --junit "$f"' in step["run"]
    assert 'test -n "$JUNIT_ARTIFACT" ||' in step["run"] and "set -euo pipefail" in step["run"]
    assert step["env"]["GH_TOKEN"] == "${{ inputs.github-token }}"


def test_the_command_exits_1_on_an_unexplained_skip_and_0_on_a_clean_run(tmp_path, capsys, monkeypatch):
    """The command line exits 1 and prints the report when a test skipped without an exemption, and exits 0 on a run where nothing skipped."""
    monkeypatch.delenv("GH_TOKEN", raising=False)
    j = _junit(tmp_path, [("test_a", "pass"), ("test_db", "skip")])
    assert cks.main(["--junit", j, "--root", str(tmp_path), "--today", "2026-10-28"]) == 1
    assert "skipped in CI" in capsys.readouterr().out
    j = _junit(tmp_path, [("test_a", "pass")])
    assert cks.main(["--junit", j, "--root", str(tmp_path), "--today", "2026-10-28"]) == 0


def test_parametrized_and_class_tests_fold_into_their_function_id(tmp_path):
    """A skipped parametrized case, or a test inside a class, is listed under its file and function, so one ci-skips.toml entry covers every case of it."""
    f = tmp_path / "junit.xml"
    f.write_text('<testsuites><testsuite>'
                 '<testcase classname="tests.test_t" name="test_db[pg]"><skipped message="no db"/></testcase>'
                 '<testcase classname="tests.test_t.TestX" name="test_y"><skipped message="no db"/></testcase>'
                 '</testsuite></testsuites>')
    assert cks.skipped_tests(str(f)) == (2, {"tests/test_t.py::test_db": "no db", "tests/test_t.py::test_y": "no db"})


class _Api:
    """A stand-in for the GitHub issues API: answers GET with the given issues and records every write."""

    def __init__(self, issues):
        self.issues, self.writes = issues, []

    def __call__(self, req, timeout=30):
        method, url = req.get_method(), req.full_url
        data = json.loads(req.data) if req.data else None
        if method == "GET":
            out = self.issues
        else:
            self.writes.append((method, url, data))
            out = {"number": 50, "state": "open", "html_url": "https://github.com/o/r/issues/50", **(data or {})}
            if method == "POST":
                self.issues = [*self.issues, {**out, "body": data["body"]}]
        return _Resp(out)


class _Resp:
    def __init__(self, out):
        self.out = out

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return json.dumps(self.out).encode()


def test_the_tracker_finds_an_exemptions_issue_by_its_marker_and_opens_one_when_none(monkeypatch):
    """The GitHub tracker finds the open issue (never a pull request) whose body carries the exemption's marker; when there is none it opens one titled with the test and its expiry, so every exemption has an issue that owes its fix."""
    mark = exemptions.marker("skip", "tests/test_t.py::test_db")
    api = _Api([{"number": 2, "state": "open", "html_url": "u2", "body": f"a pull request quoting {mark}", "pull_request": {}},
                {"number": 3, "state": "open", "html_url": "u3", "body": "an unrelated issue"},
                {"number": 7, "state": "open", "html_url": "u7", "body": f"{mark}\nold"}])
    monkeypatch.setattr(exemptions.urllib.request, "urlopen", api)
    t = exemptions.github_tracker("o/r", "token")
    assert t("skip", "tests/test_t.py::test_db", {"expires": "2026-11-05", "reason": "r"}) == \
        {"number": 7, "state": "open", "url": "u7", "created": False}
    assert api.writes == []
    api.issues = []
    got = t("skip", "tests/test_t.py::test_db", {"expires": "2026-11-05", "reason": "needs a database"})
    assert got["created"] is True and got["number"] == 50
    [(method, url, data)] = api.writes
    assert method == "POST" and url.endswith("/repos/o/r/issues") and mark in data["body"]
    assert data["title"] == "ci-kit skip exemption: tests/test_t.py::test_db (expires 2026-11-05)"


def test_ci_kits_own_ci_runs_skips_on_its_test_results_and_merge_gate_needs_it():
    """ci-kit's own workflow runs the skips check on the pytest job's junit artifact with issues: write, and its merge-gate needs the job, so a skip in ci-kit itself blocks too."""
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())
    job = wf["jobs"]["skips"]
    [step] = [s for s in job["steps"] if s.get("uses") == "./"]
    assert step["with"] == {"check": "skips", "junit-artifact": "junit"}
    assert job["needs"] == "pytest" and job["permissions"]["issues"] == "write"
    assert "skips" in wf["jobs"]["merge-gate"]["needs"]


def test_merge_gate_requires_skips_and_a_skipped_one_fails():
    """skips is in merge-gate's fixed set, so a repo cannot leave it out of needs, and a skipped skips job fails merge-gate."""
    import check_merge_gate as cmg
    ok = {n: {"result": "success"} for n in (*cmg.REQUIRED, "pytest")}
    assert "skips" in cmg.REQUIRED
    assert any("`skips` is not in this merge-gate's needs" in p for p in cmg.problems({k: v for k, v in ok.items() if k != "skips"}))
    assert cmg.problems({**ok, "skips": {"result": "skipped"}}) == ["`skips` did not pass (skipped)"]

