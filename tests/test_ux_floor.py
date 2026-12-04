"""UX floor: built public pages are findable, and an open quality-floor issue is fixed by the next PR (Client A #21).

Ported 2026-10-31 from client-a/ci-kit-fork 5864225, with a made-up grooming salon page. Research Gate 69775. Deterministic checks only; the Beautiful Scale's judged parts are not built (they need a
calibration set first).
"""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import ux_floor as ux  # noqa: E402

GOOD = """<!doctype html><html lang="en"><head><title>Example Grooming | Dog grooming</title>
<meta name="description" content="Dog grooming in Madison"><link rel="canonical" href="https://grooming.example/">
<script type="application/ld+json">{"@type": "LocalBusiness", "name": "Example Grooming"}</script></head>
<body><h1>Dog grooming</h1><p>We groom dogs of every size.</p></body></html>"""


def test_a_complete_page_scores_100():
    """A page with title, description, lang, one h1, canonical, visible words, no noindex and valid JSON-LD scores 100 (research 69775)."""
    assert ux.score(GOOD) == (100, [])


@pytest.mark.parametrize("edit,missing", [
    (("<title>Example Grooming | Dog grooming</title>", "<title></title>"), "title"),
    (('<meta name="description" content="Dog grooming in Madison">', ""), "description"),
    (('<html lang="en">', "<html>"), "lang"),
    (("<h1>Dog grooming</h1>", "<h1>a</h1><h1>b</h1>"), "one h1"),
    (('<link rel="canonical" href="https://grooming.example/">', ""), "canonical"),
    (("<h1>Dog grooming</h1><p>We groom dogs of every size.</p>", "<h1></h1><script>render()</script>"), "visible words"),
    (("<title>", '<meta name="robots" content="noindex"><title>'), "indexable"),
    (('{"@type": "LocalBusiness", "name": "Example Grooming"}', '{"@type": '), "json-ld parses"),
])
def test_each_findability_check_lowers_the_score_and_is_named(edit, missing):
    """Each missing check lowers the score and is named, from the raw HTML a crawler that runs no script receives (research 69775)."""
    s, miss = ux.score(GOOD.replace(*edit))
    assert missing in miss and s < 100


def test_noindex_or_an_empty_server_page_blocks_now(tmp_path):
    """A public page with noindex, or with no visible words in its server HTML, fails this PR: Google treats noindex as a hard exclusion and recommends main text in server HTML (research 69775, items 3 and 4)."""
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "index.html").write_text(GOOD)
    (tmp_path / "dist" / "hidden.html").write_text(GOOD.replace("<title>", '<meta name="robots" content="noindex"><title>'))
    (tmp_path / "dist" / "spa.html").write_text(GOOD.replace("<h1>Dog grooming</h1><p>We groom dogs of every size.</p>", "<div id=root></div>"))
    probs, report = ux.problems(tmp_path, {"pages": {"dir": "dist"}}, True)
    assert any("dist/hidden.html" in p and "noindex" in p for p in probs)
    assert any("dist/spa.html" in p and "no visible words" in p for p in probs)
    assert not any("index.html:" in p for p in probs) and any("| `dist/index.html` | 100 |" in r for r in report)


def test_a_page_under_the_floor_does_not_fail_now_but_is_listed_for_an_issue(tmp_path):
    """Missing hints (title, description, lang, h1, canonical, JSON-LD) are advisory per Google, so a page under 90 does not fail this PR; it is handed on to file a quality-floor issue the next PR must fix (Thor's floor, research 69775)."""
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "thin.html").write_text("<html><body><p>Some words</p></body></html>")
    under = []
    probs, _ = ux.problems(tmp_path, {"pages": {"dir": "dist"}}, True, under)
    assert probs == [] and under and under[0][0] == "dist/thin.html" and under[0][1] < 90


def test_a_floor_issue_is_filed_once_per_page_and_failures_to_file_fail_closed():
    """Each page under the floor gets one open quality-floor issue (not a duplicate per run); if the issue cannot be filed, the check fails rather than losing the score (research 69775)."""
    calls = []

    def api(method, path, body=None):
        calls.append((method, path, body))
        return [{"body": ux.FLOOR_MARK.format(page="a.html")}] if method == "GET" else {}
    assert ux.file_floor_issues([("a.html", 50, ["title"]), ("b.html", 75, ["lang"])], "o/r", api) == []
    posts = [c for c in calls if c[0] == "POST"]
    assert len(posts) == 1 and "b.html" in posts[0][2]["title"] and posts[0][2]["labels"] == ["quality-floor"]

    def broken(*a):
        raise OSError("403")
    assert any("issues: write" in p for p in ux.file_floor_issues([("b.html", 75, [])], "o/r", broken))


def test_pages_behind_a_sign_in_or_exempted_internal_pages_are_not_scored(tmp_path):
    """Screens behind a sign-in, and internal pages exempted from web RUM with a reason, are not public, so Findability does not apply (research 69775)."""
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "board.html").write_text("<html></html>")
    (tmp_path / "admin.html").write_text("<html></html>")
    c = {"pages": {"dir": ".", "login_only": ["app/"]}, "page_exemptions": [{"path": "admin.html", "reason": "internal board"}]}
    assert ux.problems(tmp_path, c, True)[0] == []


def test_a_repo_with_page_sources_but_no_built_html_fails(tmp_path):
    """Page sources with no built HTML under [pages].dir fail: Findability is checked on what crawlers receive (research 69775)."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "App.tsx").write_text("export default 1")
    assert any("no built HTML" in p for p in ux.problems(tmp_path, {"pages": {"dir": "dist"}}, True)[0])


def test_a_repo_with_no_pages_is_not_asked(tmp_path):
    """A repo with no page files and no [pages] has nothing to score (research 69775)."""
    assert ux.problems(tmp_path, {}, False) == ([], [])


def test_an_open_quality_floor_issue_must_be_fixed_or_linked_by_the_pr():
    """While a quality-floor issue is open, a PR that neither fixes nor links one fails; Fixes, Closes or Refs on it passes (Thor's rule, research 69775)."""
    assert any("#12" in p for p in ux.floor_issue_problems("Adds a page.", [12]))
    for body in ("Fixes #12", "Closes #12", "Refs #12"):
        assert ux.floor_issue_problems(body, [12, 15]) == []
    assert ux.floor_issue_problems("anything", []) == []


def test_pr_summary_fails_closed_when_it_cannot_read_issues(tmp_path, monkeypatch, capsys):
    """pr-summary looks up open quality-floor issues; when the job cannot read issues it fails with the permission to add, never passing silently (research 69775)."""
    import json
    import check_pr_summary as cps
    ev = tmp_path / "e.json"
    ev.write_text(json.dumps({"pull_request": {"body": "x", "head": {"ref": "b"}}}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(ev))
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.delenv("GH_TOKEN", raising=False)
    assert cps.main([]) == 1
    assert "give the pr-summary job issues: read" in capsys.readouterr().out


def test_the_contract_scores_the_repos_built_pages(tmp_path):
    """otel-contract runs the Findability floor on a repo's built pages (research 69775)."""
    import check_otel_contract as occ
    (tmp_path / "otel-contract.toml").write_text('[repo]\nname = "x"\nhas_database = false\ncalls_llm = false\nserves_pages = true\n'
                                                 '[pages]\ndir = "dist"\n')
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "index.html").write_text("<html><body></body></html>")
    problems, _ = occ.check(tmp_path)
    assert any(p.startswith("[ux] dist/index.html") for p in problems)


def test_pr_summary_asks_an_open_floor_issue_to_be_fixed_or_linked():
    """pr-summary reads the repo's open quality-floor issues (pull requests left out) and fails a description that neither fixes nor links one; a description that links it passes that rule, and offline (--body) nothing is looked up (research 69775)."""
    import check_pr_summary as cps
    fetch = lambda path: [{"number": 12, "labels": [{"name": "quality-floor"}]}, {"number": 13, "pull_request": {}}]  # noqa: E731
    problems = cps.floor_problems("Adds a page.", "o/r", fetch)
    assert any("#12" in p for p in problems) and not any("#13" in p for p in problems)   # #13 is a pull request
    assert cps.floor_problems("Refs #12", "o/r", fetch) == []
    assert cps.floor_problems("Adds a page.", "", None) == []


def test_the_contract_files_a_floor_issue_for_a_page_under_90_with_the_repo_token(tmp_path):
    """otel-contract files one quality-floor issue for a built page under the floor when it has the repo token, and the report says so; without a token it reports the page and files nothing (research 69775)."""
    import check_otel_contract as occ
    (tmp_path / "otel-contract.toml").write_text('[repo]\nname = "x"\nno_runtime_reason = "a static site built and served elsewhere"\n'
                                                 'serves_pages = true\n[signals.web_rum]\ntests = []\n[pages]\ndir = "dist"\n')
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "thin.html").write_text("<html><body><p>Some words</p></body></html>")
    calls = []

    def api(method, path, body=None):
        calls.append((method, path))
        return [] if method == "GET" else {}
    _, report = occ.check(tmp_path, issue_api=api, repo_name="o/r")
    assert ("POST", "repos/o/r/issues") in calls and any("quality-floor issue filed" in line for line in report)
    _, report = occ.check(tmp_path)
    assert any("not filed: no repository token" in line for line in report)


def test_every_ux_problem_starts_with_ux_so_it_can_be_exempted(tmp_path):
    """Every Findability problem starts with [ux], the prefix an [[exemptions]] entry for ux lifts while a repo moves its built pages into the check (research 69775)."""
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "a.html").write_text(GOOD.replace("<title>", '<meta name="robots" content="noindex"><title>'))
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "App.tsx").write_text("export default 1")
    probs = ux.problems(tmp_path, {"pages": {"dir": "dist"}}, True)[0] + ux.problems(tmp_path, {"pages": {"dir": "out"}}, True)[0]
    assert len(probs) >= 2 and all(p.startswith("[ux]") for p in probs)
