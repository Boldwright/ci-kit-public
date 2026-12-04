"""Socket: the Socket app's pull-request check passed on the PR's head commit.

Ported from client-a/ci-kit-fork #25, Research Gate 69720. The GitHub API is stubbed; every check run is synthetic.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import socket_check as sk  # noqa: E402


@pytest.fixture(autouse=True)
def _on_a_pull_request(monkeypatch):
    """Each test runs as a pull request event, whatever event runs ci-kit's own CI (a push to main sets push)."""
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")


def run(status="completed", conclusion="success", app="socket-security", name=sk.NAME):
    return {"app": {"slug": app}, "name": name, "status": status, "conclusion": conclusion,
            "started_at": "2026-10-30T19:00:00Z", "html_url": "https://github.com/x/y/runs/1"}


@pytest.mark.parametrize("conclusion,state", [("success", "pass"), ("neutral", "pass"), ("failure", "fail"),
                                              ("action_required", "fail"), ("cancelled", "fail"), ("timed_out", "fail")])
def test_only_a_success_or_neutral_socket_check_passes(conclusion, state):
    """Socket's PR check passes only when it concluded success or neutral; any other conclusion fails, pointing at the check (research 69720)."""
    assert sk.judge([run(conclusion=conclusion)])[0] == state


def test_another_apps_check_or_socket_project_report_does_not_count():
    """Only Socket's Pull Request Alerts check counts: another app's check or Socket's project report does not stand in for it."""
    assert sk.judge([run(app="other"), run(name="Socket Security: Project Report")])[0] == "wait"


def test_the_latest_socket_run_decides():
    """When Socket ran more than once on the commit, the latest run decides."""
    old = {**run(conclusion="failure"), "started_at": "2026-10-30T18:00:00Z"}
    assert sk.judge([old, run()])[0] == "pass"


def test_the_job_waits_for_socket_then_reports_its_result(capsys):
    """The job polls until Socket's check completes, then passes on its result."""
    answers = iter([[], [run(status="in_progress", conclusion=None)], [run()]])
    assert sk.main(["--repo", "o/r", "--sha", "abc", "--timeout", "60", "--every", "1"],
                   get=lambda *a: next(answers), sleep=lambda s: None) == 0
    assert "✅" in capsys.readouterr().out


def test_a_socket_check_that_never_appears_fails_naming_the_app(capsys):
    """If no Socket check appears before the timeout, the job fails and says the app must be installed for the repo (research 69720)."""
    assert sk.main(["--repo", "o/r", "--sha", "abc", "--timeout", "2", "--every", "1"],
                   get=lambda *a: [], sleep=lambda s: None) == 1
    assert "must be installed and enabled" in capsys.readouterr().out


def test_a_failed_socket_check_fails_the_job(capsys):
    """A Socket check that concluded failure fails the job."""
    assert sk.main(["--repo", "o/r", "--sha", "abc"], get=lambda *a: [run(conclusion="failure")], sleep=lambda s: None) == 1


def test_an_api_error_is_retried_and_then_fails(capsys):
    """A check-runs request that errors is retried until the timeout and then fails, saying the job needs checks: read, instead of crashing or passing."""
    def broken(*a):
        raise PermissionError("403")
    assert sk.main(["--repo", "o/r", "--sha", "abc", "--timeout", "2", "--every", "1"], get=broken, sleep=lambda s: None) == 1
    assert "checks: read" in capsys.readouterr().out
    answers = iter([PermissionError("502"), [run()]])

    def flaky(*a):
        a = next(answers)
        if isinstance(a, Exception):
            raise a
        return a
    assert sk.main(["--repo", "o/r", "--sha", "abc", "--timeout", "5", "--every", "1"], get=flaky, sleep=lambda s: None) == 0


def test_a_push_or_schedule_passes_without_waiting_but_a_pull_request_needs_its_head(monkeypatch, capsys):
    """On a push to main or the weekly run there is no pull request for Socket to check, so the job passes at once and says so; on a pull request a missing head commit fails instead of passing unchecked."""
    calls = []
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    assert sk.main(["--repo", "o/r", "--sha", "abc"], get=lambda *a: calls.append(a) or [], sleep=lambda s: None) == 0
    assert calls == [] and "Not a pull request (push)" in capsys.readouterr().out
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    assert sk.main(["--repo", "o/r", "--sha", ""], get=lambda *a: [run()], sleep=lambda s: None) == 1
    assert "no head commit given" in capsys.readouterr().out


def test_the_request_asks_github_for_socket_check_by_name(monkeypatch):
    """The check-runs request filters on Socket's check name on the server, so a commit with more than 100 check runs (matrix jobs) still finds it."""
    seen = []

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b'{"check_runs": []}'
    monkeypatch.setattr(sk.urllib.request, "urlopen", lambda req, timeout: seen.append(req.full_url) or Resp())
    assert sk.fetch("o/r", "abc", "t") == []
    assert "check_name=Socket+Security%3A+Pull+Request+Alerts" in seen[0] and "/commits/abc/check-runs?" in seen[0]


def test_merge_gate_requires_socket_and_a_skipped_one_fails():
    """socket is in merge-gate's fixed set, so a repo cannot leave it out, and a skipped socket job fails merge-gate."""
    import check_merge_gate as cmg
    ok = {n: {"result": "success"} for n in (*cmg.REQUIRED, "pytest")}
    assert "socket" in cmg.REQUIRED
    assert any("`socket` is not in this merge-gate's needs" in p
               for p in cmg.problems({k: v for k, v in ok.items() if k != "socket"}))
    assert cmg.problems({**ok, "socket": {"result": "skipped"}}) == ["`socket` did not pass (skipped)"]


def test_the_action_waits_on_the_pull_requests_head_commit_with_a_read_token():
    """The socket step waits on the pull request's head commit (not the merge commit Actions checks out), with the job token and the configured timeout, all through env; ci-kit's own socket job can read check runs and has no if:."""
    import yaml
    act = yaml.safe_load((ROOT / "action.yml").read_text())
    [step] = [s for s in act["runs"]["steps"] if s.get("if") == "inputs.check == 'socket'"]
    assert step["env"]["HEAD_SHA"] == "${{ github.event.pull_request.head.sha }}"
    assert step["env"]["GH_TOKEN"] == "${{ inputs.github-token }}"
    assert '--sha "$HEAD_SHA" --timeout "$SOCKET_TIMEOUT"' in step["run"]
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())
    job = wf["jobs"]["socket"]
    assert "if" not in job and job["permissions"]["checks"] == "read"

