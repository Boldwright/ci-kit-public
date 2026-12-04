"""Fix shape: a bug, mistake or incident is fixed in code with a test, never only in docs or notes, and an issue of
those kinds closes only with such a fix (Thor 2026-11-16, RFC "CI gates for fixes that are notes", PR C, decision 3
and the fix:external-or-config guardrail)."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_fix_shape as fs  # noqa: E402

BODY = "## Links\n\nFixes #12\n"


def test_a_docs_only_fix_fails_and_code_with_a_test_passes():
    """A fix that changes only docs, notes or changelog fragments fails; code plus a test plus a Fixes line passes."""
    docs = ["docs/runbook.md", "changelog.d/x.md", "ops/manual/2026-11-16-setup.sh", "README.md"]
    assert any("no executable file changed" in p for p in fs.shape(docs, BODY, set()))
    assert fs.shape(["tools/x.py", "tests/test_x.py"], BODY, set()) == []


def test_code_without_a_test_or_without_a_fixes_line_fails():
    """Code with no test fails, and so does code with a test but no Fixes line for fix-proof to prove it."""
    assert any("no test changed" in p for p in fs.shape(["tools/x.py"], BODY, set()))
    assert any("Fixes #N" in p for p in fs.shape(["tools/x.py", "tests/test_x.py"], "no link", set()))


def test_the_rule_applies_through_a_label_on_the_fixed_issue():
    """A PR with no label of its own is checked when an issue it fixes is a bug, mistake or incident."""
    assert fs.triggered(set(), [["mistake"]]) and fs.triggered({"bug"}, [])
    assert not fs.triggered({"type:enhancement"}, [["proposal"]])


def test_the_external_or_config_escape_needs_a_logged_reference():
    """fix:external-or-config passes with no code only when an "External reference:" line names where the change
    was made."""
    assert fs.shape([], "External reference: Secret Manager secret github-app-key rotated", {fs.ESCAPE}) == []
    assert fs.shape([], "rotated the key", {fs.ESCAPE})


def issue(reason="completed", labels=("bug",), number=5):
    return {"number": number, "state_reason": reason, "labels": [{"name": n} for n in labels], "body": ""}


def test_a_closed_bug_needs_a_merged_pr_with_the_fix_shape():
    """Closed as completed with no merged PR, with only a docs PR, or with a code PR not yet merged, fails; a merged
    code-and-test PR passes."""
    docs_pr = {"number": 7, "merged": True, "files": ["docs/a.md"], "body": BODY, "labels": []}
    code_pr = {"number": 8, "merged": True, "files": ["tools/a.py", "tests/test_a.py"], "body": BODY, "labels": []}
    assert fs.issue_verdict(issue(), [], [], [])[0] == "fail"
    assert fs.issue_verdict(issue(), [docs_pr], [], [])[0] == "fail"
    assert fs.issue_verdict(issue(), [docs_pr, code_pr], [], []) == ("ok", "fixed by #8")
    assert fs.issue_verdict(issue(), [docs_pr, dict(code_pr, merged=False)], [], [])[0] == "fail"   # not merged yet


def test_not_planned_is_allowed_and_a_duplicate_needs_its_link():
    """Not planned closes with no PR (labelled for the weekly report); a duplicate close needs a link to the issue it
    duplicates, from a comment or GitHub's marked_as_duplicate event."""
    assert fs.issue_verdict(issue("not_planned"), [], [], [])[0] == "not-planned"
    assert fs.issue_verdict(issue("duplicate"), [], [], [])[0] == "fail"
    assert fs.issue_verdict(issue("duplicate"), [], [{"body": "Same as #3"}], [])[0] == "not-planned"
    assert fs.issue_verdict(issue("not_planned", ("bug", "duplicate")), [], [], [{"event": "marked_as_duplicate"}])[0] \
        == "not-planned"
    assert fs.issue_verdict(issue("duplicate"), [], [{"body": "see #5"}], [])[0] == "fail"   # its own number


class FakeGitHub:
    """A recorded GitHub: closed bug #5, referenced by docs-only PR #7."""

    def __init__(self):
        self.writes = []

    def __call__(self, method, path, body=None):
        if method != "GET":
            self.writes.append((method, path, body))
            return {}
        if path.startswith("repos/o/r/issues/5/timeline"):
            return [{"event": "cross-referenced", "source": {"issue": {"number": 7, "pull_request": {},
                                                                        "repository": {"full_name": "o/r"}}}}]
        if path.startswith("repos/o/r/issues/5/comments"):
            return []
        if path == "repos/o/r/issues/5":
            return issue()
        if path.startswith("repos/o/r/pulls/7/files"):
            return [{"filename": "docs/fix-notes.md"}]
        if path == "repos/o/r/pulls/7":
            return {"number": 7, "merged": True, "body": BODY, "labels": []}
        raise AssertionError(path)


def test_a_failing_close_is_commented_and_reopened_only_once_blocking():
    """A closed bug fixed only in docs gets a comment while report-only, and is reopened once the gate blocks."""
    gh = FakeGitHub()
    fs.run_issue("o/r", 5, call=gh, get_state=lambda c: {"mode": "report", "note": "2 flagged"})
    assert [w[0] for w in gh.writes] == ["POST"] and "stays closed" in gh.writes[0][2]["body"]
    gh = FakeGitHub()
    fs.run_issue("o/r", 5, call=gh, get_state=lambda c: {"mode": "block", "note": "x"})
    assert ("PATCH", "repos/o/r/issues/5", {"state": "open"}) in gh.writes


def test_a_pr_run_flags_and_blocks_only_when_promoted(capsys):
    """On a PR fixing a bug with docs only, the PR is flagged; exit 0 while report-only, 1 once blocking."""
    def call(method, path, body=None):
        if path == "repos/o/r/pulls/9":
            return {"body": BODY, "labels": [{"name": "mistake"}]}
        if path.startswith("repos/o/r/pulls/9/files"):
            return [{"filename": "docs/a.md"}]
        if path == "repos/o/r/issues/12":
            return {"labels": []}
        raise AssertionError(path)
    flagged = []
    assert fs.run_pr("o/r", 9, call=call, get_state=lambda c: {"mode": "report", "note": "n"},
                     flag=lambda c, n: flagged.append(n)) == 0 and flagged == [9]
    assert fs.run_pr("o/r", 9, call=call, get_state=lambda c: {"mode": "block", "note": "n"},
                     flag=lambda c, n: None) == 1
