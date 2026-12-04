"""pr-summary --body checks the open quality-floor rule before a PR is opened (ci-kit-fork #72, client-a-platform #613).

A description that passed `check_pr_summary.py --body` locally then failed CI's pr-summary because the local run could
not see the repo's open quality-floor issues and said nothing about it. Each docstring is the rule its test holds."""
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_pr_summary as ps  # noqa: E402

FLOOR_LINE = "quality-floor issue(s) #383 are open"


def body_file(tmp_path, text):
    p = tmp_path / "body.md"
    p.write_text("## In three sentences\n\nOne thing. Another thing. A third thing.\n\n" + text)
    return str(p)


def test_body_with_repo_fails_when_no_open_quality_floor_issue_is_linked(tmp_path, monkeypatch, capsys):
    """With --repo, a body that links no open quality-floor issue fails locally exactly as it would in CI."""
    monkeypatch.setattr(ps, "local_fetch", lambda path: [{"number": 383}, {"number": 9, "pull_request": {}}])
    assert ps.main(["--body", body_file(tmp_path, "Refs #612\n"), "--repo", "Boldwright/ci-kit"]) == 1
    assert FLOOR_LINE in capsys.readouterr().out


def test_body_with_repo_passes_the_floor_rule_once_it_links_an_open_issue(tmp_path, monkeypatch, capsys):
    """A 'Refs #383' line on its own satisfies the floor rule, so no floor problem is printed."""
    monkeypatch.setattr(ps, "local_fetch", lambda path: [{"number": 383}])
    ps.main(["--body", body_file(tmp_path, "Refs #612\nRefs #383\n"), "--repo", "Boldwright/ci-kit"])
    out = capsys.readouterr().out
    assert FLOOR_LINE not in out and "not checked offline" not in out


def test_body_with_repo_fails_closed_when_the_issues_cannot_be_read(tmp_path, monkeypatch, capsys):
    """If the open issues cannot be read, the local check fails and says why, never a silent pass."""
    def boom(path):
        raise RuntimeError("HTTP 403")
    monkeypatch.setattr(ps, "local_fetch", boom)
    assert ps.main(["--body", body_file(tmp_path, "Refs #383\n"), "--repo", "Boldwright/ci-kit"]) == 1
    assert "could not be read" in capsys.readouterr().out


def test_body_without_repo_says_plainly_that_the_floor_rule_was_not_checked(tmp_path, capsys):
    """Without --repo the output names the unchecked rule and the flag that checks it."""
    ps.main(["--body", body_file(tmp_path, "Refs #612\n")])
    out = capsys.readouterr().out
    assert "not checked offline" in out and "--repo OWNER/REPO" in out


def test_local_fetch_uses_the_gh_cli_when_no_token_is_set(monkeypatch):
    """A session with gh signed in and no GH_TOKEN reads the issues through 'gh api', the REST path sessions allow."""
    monkeypatch.delenv("GH_TOKEN", raising=False)
    seen = {}

    def fake_run(cmd, **kw):
        seen["cmd"] = cmd
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps([{"number": 383}]), stderr="")
    monkeypatch.setattr(ps.subprocess, "run", fake_run)
    assert ps.local_fetch("repos/Boldwright/ci-kit/issues?labels=quality-floor&state=open&per_page=100") == [{"number": 383}]
    assert seen["cmd"][:2] == ["gh", "api"] and "labels=quality-floor" in seen["cmd"][2]


def test_body_ignores_the_labels_of_the_pull_request_this_job_runs_in(tmp_path, monkeypatch, capsys):
    """A --body check has no pull request yet, so the labels of whatever PR event the job runs in (in CI, ci-kit's own PR) never decide its sections: a type:enhancement event does not demand a Value claim from the body."""
    ev = tmp_path / "event.json"
    ev.write_text(json.dumps({"pull_request": {"body": "", "head": {"ref": "b"}, "labels": [{"name": "type:enhancement"}]}}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(ev))
    ps.main(["--body", body_file(tmp_path, "Refs #612\n")])
    assert "Value claim" not in capsys.readouterr().out
