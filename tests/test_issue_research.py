"""Proposals: a fix proposed in an issue cites its research, like a PR does.

Ported from client-a/ci-kit-fork #26, Research Gate 69741. Issues and the GitHub API are synthetic stand-ins.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import issue_research as ir  # noqa: E402

GOOD = "## Proposed fix\nDo X.\n\n## Research\n- Research Gate 69720 (FLAGGED, MEDIUM): Socket.\n"


def test_an_issue_is_a_proposal_by_label_or_heading():
    """An issue with the proposal label or a "## Proposed fix" or "## Proposal" heading is a proposal; a bug report is not (research 69741)."""
    assert ir.is_proposal("text", ["proposal"]) and ir.is_proposal("## Proposed fix\nx", [])
    assert ir.is_proposal("### Proposal\nx", []) and not ir.is_proposal("Steps to reproduce", ["bug"])


def test_a_proposal_citing_a_saved_record_passes():
    """A proposal naming a Research Gate run whose record is saved in docs/research passes (research 69741)."""
    assert ir.problems(GOOD, [], str(ROOT)) == []


def test_a_proposal_without_research_or_with_an_unsaved_run_fails():
    """A proposal that names no run, or a run with no saved record, fails, as a PR would (research 69741)."""
    assert any("names no Research Gate run" in p for p in ir.problems("## Proposed fix\nDo X.", [], str(ROOT)))
    assert any("has no record" in p for p in ir.problems("## Proposal\nResearch Gate 11111 says so.", [], str(ROOT)))


def test_an_issue_that_is_not_a_proposal_is_not_asked(tmp_path, capsys):
    """A plain issue is not a proposal, so nothing is required of it."""
    assert ir.problems("Steps to reproduce", [], str(ROOT)) == []
    f = tmp_path / "b.md"
    f.write_text("Steps to reproduce")
    assert ir.main(["--body-file", str(f)]) == 0 and "Not a proposal" in capsys.readouterr().out


def test_the_job_labels_a_failing_proposal_and_unlabels_it_once_it_passes(tmp_path, monkeypatch):
    """On the issue event, a failing proposal gets the needs-research label and a passing one loses it, so the state is visible on the issue itself."""
    calls = []
    ev = tmp_path / "e.json"
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(ev))
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setenv("GITHUB_WORKSPACE", str(ROOT))
    ev.write_text(json.dumps({"issue": {"number": 7, "body": "## Proposed fix\nx", "labels": []}}))
    assert ir.main([], api=lambda *a: calls.append(a)) == 1
    assert calls[-1][0] == "POST" and calls[-1][2] == {"labels": ["needs-research"]}
    ev.write_text(json.dumps({"issue": {"number": 7, "body": GOOD, "labels": [{"name": "needs-research"}]}}))
    assert ir.main([], api=lambda *a: calls.append(a)) == 0
    assert calls[-1][0] == "DELETE" and calls[-1][1].endswith("/labels/needs-research")


def test_an_issue_that_stops_being_a_proposal_loses_the_needs_research_label(tmp_path, monkeypatch, capsys):
    """When the proposal label or heading is removed, the issue is no longer held to the rule, so a needs-research label left from before is removed instead of staying on the issue."""
    calls = []
    ev = tmp_path / "e.json"
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(ev))
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setenv("GITHUB_WORKSPACE", str(ROOT))
    ev.write_text(json.dumps({"issue": {"number": 7, "body": "Steps to reproduce", "labels": [{"name": "needs-research"}]}}))
    assert ir.main([], api=lambda *a: calls.append(a)) == 0
    assert calls == [("DELETE", "repos/o/r/issues/7/labels/needs-research")]
    assert "Not a proposal" in capsys.readouterr().out


def test_the_proposal_uses_pr_summarys_own_research_rule(monkeypatch):
    """A proposal is judged by the same function pr-summary uses for a pull request's research, with its figure notices kept, so an issue and a PR can never be held to different rules."""
    seen = []
    monkeypatch.setattr(ir.check_pr_summary, "research_problems",
                        lambda body, root, notices: seen.append((body, root, notices)) or ["x"])
    notes = []
    assert ir.problems("## Proposal\nResearch Gate 69720", [], "/r", notes) == ["x"]
    [(body, root, given)] = seen
    assert (body, root) == ("## Proposal\nResearch Gate 69720", "/r") and given is notes


def test_the_issue_workflow_runs_on_every_label_change_and_can_label():
    """The issue-research workflow runs when an issue is opened, edited, reopened, labelled or unlabelled, with issues: write and nothing more, so the label always follows the issue's current state."""
    import yaml
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "issue-research.yml").read_text())
    on = wf.get("on") or wf.get(True)
    assert set(on["issues"]["types"]) == {"opened", "edited", "reopened", "labeled", "unlabeled"}
    job = wf["jobs"]["proposal"]
    assert wf["permissions"] == {} and job["permissions"] == {"contents": "read", "issues": "write"}
    assert job["steps"][-1]["with"] == {"check": "issue-research"}

