"""Pre-review audit: a change to tools/, .claude/ or .github/ is checked for manual steps written in place of code,
global changes with no guard and setup that is not safe to run twice, and the agent fixes them before a person is
asked to review, with at most 3 bounce-backs per rule (Thor 2026-11-16, RFC "CI gates for fixes that are notes", PR D
and the bounce-back guardrail)."""
from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import pre_review_audit as pa  # noqa: E402


def rules(path, text):
    lines = text.splitlines()
    return [r for r, _n, _t in pa.findings(path, lines, set(range(1, len(lines) + 1)))]


def test_a_manual_step_in_place_of_code_is_found():
    """A comment or doc in scope telling a person to run a one-time setup, or to remember a step, is a finding."""
    assert rules("tools/setup.py", "# One-time setup: run this manually before the first push\n") == ["manual-step"]
    assert rules(".claude/skills/x/SKILL.md", "Remember to start Postgres first.\n") == ["manual-step"]
    assert rules("tools/setup.py", "# starts Postgres when it is not running\n") == []


def test_a_global_change_needs_a_presence_guard_or_a_reason():
    """apt-get, systemctl, pip, git config --global and writes under /etc need a presence check in the 15 lines above,
    or a `# state-change:` note of 5+ words."""
    assert rules("tools/s.sh", "apt-get install -y postgresql-16-pgvector\n") == ["global-state"]
    assert rules("tools/s.sh", "if ! dpkg -s postgresql-16-pgvector; then\n  apt-get install -y postgresql-16-pgvector\nfi\n") == []
    assert rules("tools/s.sh", "git config --global user.name x  # state-change: CI image only, rebuilt every job\n") == []
    assert rules("tools/s.sh", "echo x | sudo tee /etc/foo.conf\n") == ["global-state"]
    assert rules("tools/s.py", "subprocess.run(['pip', 'install', 'x'])\n") == ["global-state"]


def test_a_message_naming_a_command_or_a_fresh_ci_runner_is_not_a_change():
    """In Python only a command a call runs counts, not an error message or docstring naming pip install; and a
    workflow's install is not a global change, since every audited runner is a fresh machine or container."""
    assert rules("tools/s.py", 'raise RuntimeError("needs xlrd (pip3 install -r requirements.txt)")\n') == []
    assert rules(".github/workflows/ci.yml", "      - run: pip install -r requirements-dev.txt\n") == []


def test_setup_that_is_not_safe_to_run_twice_is_found():
    """mkdir without -p, makedirs or Path.mkdir without exist_ok=True, and initdb with no folder check are findings."""
    assert rules("tools/s.sh", "mkdir /tmp/x\n") == ["idempotency"] and rules("tools/s.sh", "mkdir -p /tmp/x\n") == []
    assert rules("tools/s.py", "os.makedirs(d)\n") == ["idempotency"]
    assert rules("tools/s.py", "os.makedirs(d, exist_ok=True)\n") == []
    assert rules("tools/s.sh", "initdb -D \"$DATA\"\n") == ["idempotency"]
    assert rules("tools/s.sh", "[ -d \"$DATA\" ] || initdb -D \"$DATA\"\n") == []


def test_only_files_under_tools_claude_or_github_and_not_tests_are_audited():
    """The audit covers tools/ at any depth, .claude/ and .github/, and never test files."""
    assert pa.in_scope("tax-runner/tools/x.py") and pa.in_scope(".claude/settings.json")
    assert pa.in_scope(".github/workflows/ci.yml") and not pa.in_scope("runner/x.py")
    assert not pa.in_scope("tools/tests/test_x.py")


def test_only_added_lines_are_read_from_the_real_diff(tmp_path):
    """Lines the PR did not add are never findings: an old unguarded apt-get stays out, a new one is found."""
    g = lambda *a: subprocess.run(["git", "-C", str(tmp_path), *a], check=True, capture_output=True)
    g("init", "-q")
    g("config", "user.email", "t@example.com")
    g("config", "user.name", "t")
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools/s.sh").write_text("apt-get install -y a\n")
    g("add", "-A")
    g("commit", "-q", "-m", "base")
    base = subprocess.run(["git", "-C", str(tmp_path), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    (tmp_path / "tools/s.sh").write_text("apt-get install -y a\necho ok\napt-get install -y b\n")
    g("commit", "-qam", "head")
    assert [(r, n) for r, _p, n, _t in pa.audit(base, tmp_path)] == [("global-state", 3)]


def test_bounce_backs_count_per_rule_per_new_head_and_escalate_after_three():
    """Each new head commit that still fails a rule counts one bounce-back; the 4th sets needs:thor instead of
    claude-fixing, and a rerun on the same commit does not count."""
    st = {}
    for head in ("a", "b", "c"):
        st = pa.bounce(st, {"global-state"}, head)
    assert st["counts"] == {"global-state": 3} and pa.labels_to_set(st, "block", True) == (["claude-fixing"], [])
    assert pa.bounce(st, {"global-state"}, "c")["counts"] == {"global-state": 3}
    st = dict(pa.bounce(st, {"global-state"}, "d"), added_fixing=True)
    assert pa.labels_to_set(st, "block", True) == (["needs:thor"], ["claude-fixing"])


def test_a_clean_run_removes_only_the_label_this_audit_added_and_report_only_sets_none():
    """A clean run removes claude-fixing only when the audit added it (merge-queue sets it too), and while the gate is
    report-only no label is set."""
    assert pa.labels_to_set({"counts": {}, "added_fixing": True}, "block", False) == ([], ["claude-fixing"])
    assert pa.labels_to_set({"counts": {}, "added_fixing": False}, "block", False) == ([], [])
    assert pa.labels_to_set({"counts": {"x": 1}}, "report", True) == ([], [])


class FakePR:
    def __init__(self, labels=(), comments=(), reviewers=()):
        self.labels, self.comments, self.reviewers, self.writes = list(labels), list(comments), list(reviewers), []

    def __call__(self, method, path, body=None):
        if method == "GET" and path.endswith("/comments?per_page=100"):
            return self.comments
        if method == "GET":
            return {"labels": [{"name": n} for n in self.labels], "requested_reviewers":
                    [{"login": r} for r in self.reviewers], "user": {"login": "claude"}}
        self.writes.append((method, path, body))
        return {"id": 1}


def test_findings_comment_once_and_edit_it_in_place_with_the_bounce_state():
    """The first failing run posts one comment and sets claude-fixing; the next edits that comment, carrying the count."""
    gh = FakePR()
    found = [("global-state", "tools/s.sh", 1, "apt-get install -y a")]
    st = pa.publish("o/r", 3, found, "h1", {"mode": "block", "note": "n"}, call=gh)
    assert [w[0] for w in gh.writes] == ["POST", "POST"] and st["added_fixing"] is True
    gh2 = FakePR(comments=[{"id": 9, "body": gh.writes[0][2]["body"]}])
    st2 = pa.publish("o/r", 3, found, "h2", {"mode": "block", "note": "n"}, call=gh2)
    assert gh2.writes[0][:2] == ("PATCH", "repos/o/r/issues/comments/9") and st2["counts"] == {"global-state": 2}


def test_review_is_requested_only_when_nothing_is_left_to_fix():
    """After a green merge-gate the reviewer is asked once, never while claude-fixing or needs:thor is on the PR."""
    gh = FakePR(labels=["claude-fixing"])
    assert pa.request_review("o/r", 3, "thor", call=gh).startswith("not requested") and gh.writes == []
    gh = FakePR()
    assert pa.request_review("o/r", 3, "thor", call=gh) == "review requested from thor"
    assert gh.writes == [("POST", "repos/o/r/pulls/3/requested_reviewers", {"reviewers": ["thor"]})]
    assert pa.request_review("o/r", 3, "thor", call=FakePR(reviewers=["thor"])) == "already requested"
