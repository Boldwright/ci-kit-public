"""Past mistakes: each stays guarded by a test, and a PR near one is shown it (Client A #23, Research Gate 69741).

Ported 2026-10-31 from client-a/ci-kit-fork 5864225."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import past_mistakes as pm  # noqa: E402

GUARD = "tests/test_src.py::test_only_https_sources_are_ever_fetched"
ENTRY = ('[[mistake]]\nid = "2026-10-29-http-source"\nwhat = "an http source was fetched"\nrule = "https only"\n'
         'paths = ["tools/verify_*.py"]\nguard = "' + GUARD + '"\n')


def repo(tmp_path, text=ENTRY):
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "mistakes.toml").write_text(text)
    return tmp_path


def exists(root, t):
    return t == GUARD


def test_a_guarded_mistake_passes_and_is_shown_on_a_pr_that_touches_its_code(tmp_path):
    """A mistake whose guard test exists and passed passes; a PR changing a file under its paths gets a row naming the mistake, its rule and its guard (research 69741)."""
    problems, report = pm.problems(repo(tmp_path), ["tools/verify_sources.py"], {GUARD: "passed"}, exists)
    assert problems == [] and any("2026-10-29-http-source" in line and "https only" in line for line in report)


def test_a_pr_elsewhere_is_not_shown_the_mistake(tmp_path):
    """A PR that changes none of the mistake's paths is not shown it, so the list stays about the code at hand."""
    _, report = pm.problems(repo(tmp_path), ["README.md"], {GUARD: "passed"}, exists)
    assert report == []


def test_a_mistake_whose_guard_is_missing_or_did_not_pass_fails(tmp_path):
    """A past mistake is closed only by a test that would catch it again: a guard that does not exist, failed, or did not run fails (research 69741)."""
    r = repo(tmp_path)
    assert any("does not exist" in p for p in pm.problems(r, None, None, lambda root, t: False)[0])
    assert any("failed in this run" in p for p in pm.problems(r, None, {GUARD: "failed"}, exists)[0])
    assert any("did not run" in p for p in pm.problems(r, None, {}, exists)[0])


def test_an_incomplete_misdated_or_duplicate_entry_fails(tmp_path):
    """Each mistake has every field, a dated id, and appears once."""
    assert any("missing rule" in p for p in pm.problems(repo(tmp_path / "a", ENTRY.replace('rule = "https only"\n', "")), None, None, exists)[0])
    assert any("YYYY-MM-DD" in p for p in pm.problems(repo(tmp_path / "b", ENTRY.replace("2026-10-29-", "")), None, None, exists)[0])
    assert any("listed twice" in p for p in pm.problems(repo(tmp_path / "c", ENTRY + ENTRY), None, None, exists)[0])


def test_a_repo_without_mistakes_toml_has_nothing_to_check(tmp_path):
    """No mistakes.toml means no past mistakes recorded yet: nothing fails and nothing is listed."""
    assert pm.problems(tmp_path, ["x.py"], {}, exists) == ([], [])


def test_the_contract_runs_the_mistakes_check(tmp_path):
    """otel-contract fails a repo whose recorded mistake has no guard test, and lists a recorded mistake on the Summary page of a PR that changes its code (research 69741)."""
    import check_otel_contract as occ
    (tmp_path / "otel-contract.toml").write_text('[repo]\nname = "x"\nhas_database = false\ncalls_llm = false\nserves_pages = false\n')
    repo(tmp_path)
    problems, _ = occ.check(tmp_path)
    assert any(p.startswith("[mistakes]") for p in problems)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_src.py").write_text("def test_only_https_sources_are_ever_fetched():\n    pass\n")
    _, report = occ.check(tmp_path, changed=["tools/verify_sources.py"])
    assert any("2026-10-29-http-source" in line for line in report)
