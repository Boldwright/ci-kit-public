"""Red-CI discipline (agent harness layer H, Boldwright/ci-kit#100): no push to a branch whose CI failed until the failed
log was read, as a ledger entry that only a real log fetch can verify, and the failure was reproduced on the commit
being pushed; after two failed heads in a row, the failing line is quoted first. Motivating mistake:
client-a/platform#1108 (two guessed CI fixes, each a full prepush and CI round)."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))


def guard():
    spec = importlib.util.spec_from_file_location("ci_red_guard", ROOT / "agent" / "ci_red_guard.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def repro():
    spec = importlib.util.spec_from_file_location("repro", ROOT / "agent" / "repro.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git(cwd, *a):
    return subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q", "-b", "fix-x")
    _git(r, "config", "user.email", "t@example.com")
    _git(r, "config", "user.name", "t")
    _git(r, "remote", "add", "origin", "http://proxy@127.0.0.1:9/git/Owner/proj")
    (r / "a.py").write_text("x = 1\n")
    _git(r, "add", "-A")
    _git(r, "commit", "-qm", "first")
    return r


def run(i, sha, conclusion="failure", name="merge-gate", t="2026-11-16T22:00:00Z"):
    return {"id": i, "name": name, "status": "completed", "conclusion": conclusion, "head_sha": sha,
            "created_at": t, "html_url": f"https://github.com/Owner/proj/actions/runs/{i}",
            "pull_requests": [{"number": 7}]}


class GH:
    """A recorded GitHub for the guard: the branch's runs and one run's jobs."""

    def __init__(self, runs, failed_job=555001):
        self.runs, self.job = runs, failed_job

    def __call__(self, path):
        if "/jobs" in path:
            return {"jobs": [{"id": self.job, "conclusion": "failure"}, {"id": 555002, "conclusion": "success"}]}
        return {"workflow_runs": self.runs}


LOG = ("2026-11-16T22:01:00.1Z tests/test_x.py::test_stop FAILED\n"
       "2026-11-16T22:01:00.2Z E       AssertionError: assert ('STOP REFUSED' in 'STOPPED run-prepare-r')\n"
       "2026-11-16T22:01:00.3Z FAILED tests/test_x.py::test_stop - AssertionError: assert ('STOP REFUSED')\n"
       "Reproduce locally: python -m pytest -q tests/test_x.py\n")


def post(g, repo, command, out=LOG, err=""):
    return g.post({"tool_name": "Bash", "tool_input": {"command": command},
                   "tool_response": {"stdout": out, "stderr": err}}, repo)


def transcript(tmp_path, *commands):
    p = tmp_path / "t.jsonl"
    p.write_text("\n".join(json.dumps({"message": {"role": "assistant", "content": [
        {"type": "tool_use", "name": "Bash", "input": {"command": c}}]}}) for c in commands) + "\n")
    return str(p)


def test_a_push_to_a_red_branch_with_no_log_read_is_refused_and_logged_as_blocking(repo):
    """CI failed on the branch and nothing read its log: the push is refused, naming both ways to read it, and the red
    run becomes a BLOCKING ledger entry ci_failure:<run_id> carrying the failed job ids."""
    g = guard()
    sha = _git(repo, "rev-parse", "HEAD")
    why = g.decide("git push origin fix-x", str(repo), None, api=GH([run(901, sha)]))
    assert why and "is BLOCKING until you read the failed log" in why
    assert "gh run view 901 --log-failed" in why and "actions/jobs/<job id>/logs" in why and "555001" in why
    es = g.entries(repo, "fix-x")
    assert len(es) == 1 and es[0]["kind"] == "blocking" and es[0]["claim"].startswith("ci_failure:901 ")
    assert es[0]["failed_jobs"] == ["555001"] and g.unknown.entry_problems(es[0], repo) == []


def test_both_log_reads_verify_the_entry_and_a_failed_fetch_does_not(repo):
    """gh run view <id> --log-failed and gh api .../actions/jobs/<failed job>/logs both flip the entry to VERIFIED with
    the failing lines and the log's Reproduce locally command, recording the read in the repository's own .agent/
    (never the current directory); a 404, an empty read or an echo of the command never does, and a job that is not
    the run's failed job does not either."""
    g = guard()
    sha = _git(repo, "rev-parse", "HEAD")
    g.decide("git push", str(repo), None, api=GH([run(901, sha)]))
    assert post(g, repo, "gh api repos/Owner/proj/actions/jobs/555001/logs", out="", err="HTTP 404: Not Found") is None
    assert post(g, repo, "echo gh run view 901 --log-failed") is None
    assert post(g, repo, "gh api repos/Owner/proj/actions/jobs/555002/logs") is None
    rid = post(g, repo, "gh api repos/Owner/proj/actions/jobs/555001/logs | tail -200")
    e = g.find_ci(g.entries(repo, "fix-x"), 901)
    assert rid and not g.unknown.is_open(e) and e["read_by"] == "posttooluse"
    assert e["repro_command"] == "python -m pytest -q tests/test_x.py" and any("AssertionError" in x for x in e["error_lines"])
    assert (repo / ".agent" / "session_reads.jsonl").is_file() and not (pathlib.Path.cwd() / ".agent").exists()
    assert g.log_target("gh run view 901 --log-failed") == ("run", "901")
    assert g.log_target("gh run view --log-failed 901") == ("run", "901")


def test_after_the_read_the_push_still_needs_a_passing_local_reproduction_of_this_commit(repo, tmp_path):
    """A read is not enough: the push needs agent/repro.py to have run the log's own reproduce command on this commit,
    clean, with exit 0; a dirty run, another command or a failing run is refused, and the right one is allowed."""
    g, r = guard(), repro()
    sha = _git(repo, "rev-parse", "HEAD")
    api = GH([run(901, sha)])
    g.decide("git push", str(repo), None, api=api)
    read = "gh run view 901 --log-failed"
    post(g, repo, read)
    t = transcript(tmp_path, read)
    assert "no local reproduction" in g.decide("git push", str(repo), t, api=api)
    r.record(repo, "901", ["python", "-m", "pytest", "-q"], 0)
    assert "says to reproduce with" in g.decide("git push", str(repo), t, api=api)
    r.record(repo, "901", ["python", "-m", "pytest", "-q", "tests/test_x.py"], 1)
    assert "still fails" in g.decide("git push", str(repo), t, api=api)
    (repo / "a.py").write_text("x = 2\n")
    r.record(repo, "901", ["python", "-m", "pytest", "-q", "tests/test_x.py"], 0)
    assert "uncommitted" in g.decide("git push", str(repo), t, api=api)
    (repo / "a.py").write_text("x = 1\n")
    r.record(repo, "901", ["python", "-m", "pytest", "-q", "tests/test_x.py"], 0)
    assert g.decide("git push", str(repo), t, api=api) is None
    assert ".agent/local_repro.json" in (repo / ".git" / "info" / "exclude").read_text()
    assert _git(repo, "status", "--porcelain", "--untracked-files=no") == ""


def test_a_resolve_written_by_hand_does_not_count(repo, tmp_path):
    """An entry flipped by editing the ledger, or one whose read is not in this session's transcript, is refused."""
    g = guard()
    sha = _git(repo, "rev-parse", "HEAD")
    api = GH([run(901, sha)])
    g.decide("git push", str(repo), None, api=api)
    e = g.find_ci(g.entries(repo, "fix-x"), 901)
    g.append(repo, "fix-x", dict(e, resolved="2026-11-16T22:30:00+00:00", evidence="gh run view 901 --log-failed"))
    assert "without a log read" in g.decide("git push", str(repo), transcript(tmp_path, "ls"), api=api)
    post(g, repo, "gh run view 901 --log-failed")
    assert "without a log read" in g.decide("git push", str(repo), transcript(tmp_path, "ls"), api=api)


def test_a_third_push_after_two_failed_heads_needs_the_failing_line_quoted(repo, tmp_path):
    """Two head commits in a row failed the same workflow: even with the read and a passing reproduction, the push is
    refused until a ledger entry quotes a failing log line word for word (or a person takes it: needs:thor)."""
    g, r = guard(), repro()
    sha = _git(repo, "rev-parse", "HEAD")
    api = GH([run(902, sha, t="2026-11-16T22:20:00Z"), run(901, "0" * 40, t="2026-11-16T22:00:00Z"),
              run(900, "1" * 40, conclusion="success", t="2026-11-16T21:00:00Z")])
    g.decide("git push", str(repo), None, api=api)
    read = "gh run view 902 --log-failed"
    post(g, repo, read)
    r.record(repo, "902", ["python", "-m", "pytest", "-q", "tests/test_x.py"], 0)
    t = transcript(tmp_path, read)
    why = g.decide("git push", str(repo), t, api=api)
    assert why and "Two pushes in a row" in why and "needs:thor" in why
    g.append(repo, "fix-x", {"id": "U-0000beef", "kind": "blocking", "claim":
                             "E       AssertionError: assert ('STOP REFUSED' in 'STOPPED run-prepare-r')"})
    assert g.decide("git push", str(repo), t, api=api) is None
    assert g.failed_heads(api.runs, "merge-gate") == 2


def test_green_branches_other_commands_and_an_unreadable_github_are_never_blocked(repo):
    """Only a push to a red branch is refused: a green branch, a non-push command, a delete push, main, and a GitHub
    that cannot be read (fail open, said on stderr) all pass."""
    g = guard()
    sha = _git(repo, "rev-parse", "HEAD")
    assert g.decide("git push", str(repo), None, api=GH([run(9, sha, conclusion="success")])) is None
    assert g.decide("git status", str(repo), None, api=GH([run(9, sha)])) is None
    assert g.decide("git push origin --delete fix-x", str(repo), None, api=GH([run(9, sha)])) is None
    assert g.decide("git push origin main", str(repo), None, api=GH([run(9, sha)])) is None
    assert g.decide("git push", str(repo), None, api=lambda p: None) is None
    assert g.pushed_branch("python3 tools/shallow_git.py push fix-x", str(repo)) == "fix-x"
    assert g.repo_of("http://proxy@127.0.0.1:9/git/Owner/proj") == "Owner/proj"


def test_the_hook_speaks_claude_codes_pretooluse_and_posttooluse_shapes(repo, monkeypatch):
    """pre answers a refused push with permissionDecision deny and its reason; post answers a verifying read with
    additionalContext; anything else prints nothing."""
    import io
    g = guard()
    monkeypatch.setattr(g, "decide", lambda c, cwd, t, api=None: "red" if "push" in c else None)
    out = io.StringIO()
    g.main(["pre"], stdin=io.StringIO(json.dumps({"tool_name": "Bash", "cwd": str(repo),
                                                   "tool_input": {"command": "git push"}})), stdout=out)
    got = json.loads(out.getvalue())["hookSpecificOutput"]
    assert got["permissionDecision"] == "deny" and got["permissionDecisionReason"] == "red"
    out = io.StringIO()
    g.main(["pre"], stdin=io.StringIO(json.dumps({"tool_name": "Bash", "cwd": str(repo),
                                                   "tool_input": {"command": "ls"}})), stdout=out)
    assert out.getvalue() == ""
