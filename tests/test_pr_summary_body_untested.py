"""pr-summary --body --repo looks up each "Not tested" link before a PR is opened (ci-kit #145).

#137's "Not tested" item linked #135 (a pull request) and #136 (no planned-test label). The local --body check passed
because it never looked the links up, and pr-summary failed in CI (run 45749601057). Each docstring is the rule its
test holds."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_pr_summary as ps  # noqa: E402

REPO = "Boldwright/ci-kit"
GOOD = {"number": 136, "state": "open", "labels": [{"name": "planned-test"}], "body": "Due: 2999-01-01"}


def body_file(tmp_path, untested):
    p = tmp_path / "body.md"
    p.write_text("## In three sentences\n\nOne thing. Another thing. A third thing.\n\n"
                 "### 8. Not tested\n" + untested + "\n")
    return str(p)


def fake(issues):
    """local_fetch stand-in: the floor query gets no open issues, an issue path gets its row."""
    def fetch(path):
        if "labels=quality-floor" in path:
            return []
        return issues[int(path.rsplit("/", 1)[1])]
    return fetch


def run(tmp_path, monkeypatch, capsys, issues, item, repo=True):
    monkeypatch.setattr(ps, "local_fetch", fake(issues))
    argv = ["--body", body_file(tmp_path, item)] + (["--repo", REPO] if repo else [])
    ps.main(argv)
    return capsys.readouterr().out


def test_body_with_repo_reports_a_not_tested_link_to_a_pull_request(tmp_path, monkeypatch, capsys):
    """With --repo, a Not tested item that links only a pull request fails locally, as #137 failed in CI."""
    out = run(tmp_path, monkeypatch, capsys, {135: {"number": 135, "state": "open", "pull_request": {}}},
              "- the CI wall time after merge: #135")
    assert "#135 is a pull request, not an issue" in out


def test_body_with_repo_reports_a_not_tested_issue_without_the_planned_test_label(tmp_path, monkeypatch, capsys):
    """With --repo, a Not tested item that links an issue with no planned-test label fails locally."""
    out = run(tmp_path, monkeypatch, capsys, {136: dict(GOOD, labels=[])}, "- the CI wall time after merge: #136")
    assert "#136 has no planned-test label" in out


def test_body_with_repo_reports_a_not_tested_issue_with_no_due_line(tmp_path, monkeypatch, capsys):
    """With --repo, a planned-test issue whose body has no Due: YYYY-MM-DD line fails locally."""
    out = run(tmp_path, monkeypatch, capsys, {136: dict(GOOD, body="no date here")}, "- the CI wall time: #136")
    assert "#136 has no Due: YYYY-MM-DD line" in out


def test_body_with_repo_passes_a_not_tested_item_linking_an_open_dated_planned_test_issue(tmp_path, monkeypatch, capsys):
    """An open planned-test issue with a future Due line satisfies the item, so no Not tested problem is printed."""
    out = run(tmp_path, monkeypatch, capsys, {136: GOOD}, "- the CI wall time after merge: #136")
    assert '"Not tested" item' not in out


def test_body_without_repo_never_looks_up_not_tested_links_and_says_so(tmp_path, monkeypatch, capsys):
    """Without --repo nothing is fetched, and the note names the Not tested lookup as not checked and the flag that checks it."""
    def boom(path):
        raise AssertionError("fetched without --repo")
    monkeypatch.setattr(ps, "local_fetch", boom)
    ps.main(["--body", body_file(tmp_path, "- the CI wall time after merge: #135")])
    out = capsys.readouterr().out
    assert "not checked offline" in out and '"Not tested" link' in out and "--repo OWNER/REPO" in out
