"""Change-aware signals: a PR's tests emit the telemetry of what the PR changed (Client A #24, Research Gate 69619).

Ported 2026-10-31 from client-a/ci-kit-fork 5864225."""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import change_signals as cs  # noqa: E402
import check_otel_contract as occ  # noqa: E402

DB_CODE = 'import subprocess\n\n\ndef q():\n    subprocess.run(["psql", "-c", "select 1"])\n'
LLM_CODE = "import anthropic\n\n\ndef ask():\n    return anthropic.Anthropic()\n"
PLAIN = "def add(a, b):\n    return a + b\n"
T = "tests/test_store.py::test_query"


def repo(tmp_path, files):
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return tmp_path


def db_span(scope="tools.store", test=T, server="db.example"):
    attrs = {"db.system.name": "postgresql"}
    if server:
        attrs["server.address"] = server
    return {"scope": scope, "name": "SELECT", "kind": "CLIENT", "attributes": attrs, "test": test}


def test_a_changed_database_file_whose_own_db_span_a_test_emitted_passes(tmp_path):
    """A changed file that runs psql passes when a test emitted a database CLIENT span with server.address from that file's own module (research 69619)."""
    r = repo(tmp_path, {"tools/store.py": DB_CODE})
    problems, report = cs.problems(r, ["tools/store.py"], {"spans": [db_span()]}, {})
    assert problems == [] and any("✅ db span from a test" in line for line in report)


def test_a_changed_database_file_with_only_another_modules_span_fails(tmp_path):
    """Another module's database span does not cover the changed file: each changed database path is tested on its own (research 69619)."""
    r = repo(tmp_path, {"tools/store.py": DB_CODE})
    problems, _ = cs.problems(r, ["tools/store.py"], {"spans": [db_span(scope="tools.other")]}, {})
    assert any(p.startswith("[changes] tools/store.py uses a database") for p in problems)


def test_a_db_span_outside_any_test_or_without_its_server_does_not_count(tmp_path):
    """A span emitted outside any test (import, setup) or missing server.address does not prove the changed path."""
    r = repo(tmp_path, {"tools/store.py": DB_CODE})
    for span in (db_span(test=""), db_span(server=None)):
        problems, _ = cs.problems(r, ["tools/store.py"], {"spans": [span]}, {})
        assert problems, span


def test_a_changed_llm_file_needs_a_genai_span_from_its_own_module(tmp_path):
    """A changed file that imports an LLM client needs a GenAI span from its own module, emitted during a test (research 69619)."""
    r = repo(tmp_path, {"tools/drafter.py": LLM_CODE})
    problems, _ = cs.problems(r, ["tools/drafter.py"], {"spans": []}, {})
    assert any("calls an LLM" in p for p in problems)
    gen = {"scope": "tools.drafter", "name": "chat", "kind": "CLIENT", "attributes": {"gen_ai.provider.name": "anthropic"}, "test": "t::x"}
    assert cs.problems(r, ["tools/drafter.py"], {"spans": [gen]}, {})[0] == []


def test_a_changed_page_needs_a_web_rum_test(tmp_path):
    """A changed page file needs [signals.web_rum] naming tests in otel-contract.toml (research 69619)."""
    r = repo(tmp_path, {"site/index.html": "<html></html>"})
    assert any("[signals.web_rum]" in p for p in cs.problems(r, ["site/index.html"], {"spans": []}, {})[0])
    ok = {"signals": {"web_rum": {"tests": ["tests/test_site.py::test_rum"]}}}
    assert cs.problems(r, ["site/index.html"], {"spans": []}, ok)[0] == []


def test_changed_files_that_touch_nothing_or_are_tests_or_removed_are_not_asked(tmp_path):
    """Plain code, test files and paths no longer in the tree need no matching span."""
    r = repo(tmp_path, {"tools/math.py": PLAIN, "tests/test_store.py": DB_CODE})
    problems, report = cs.problems(r, ["tools/math.py", "tests/test_store.py", "tools/gone.py"], {"spans": []}, {})
    assert problems == [] and report == []


def test_the_contract_runs_the_change_aware_check_only_with_a_changed_list(tmp_path):
    """otel-contract runs the change-aware check when given the PR's changed files (--changed), and not on a push without them."""
    r = repo(tmp_path, {"tools/store.py": DB_CODE, "otel-contract.toml":
                        '[repo]\nname = "x"\nhas_database = true\ncalls_llm = false\nserves_pages = false\n'})
    cap = tmp_path / "cap.json"
    cap.write_text(json.dumps({"capture": "ci-kit-otel", "version": 1, "spans": [], "metrics": [], "logs": [], "leaks": []}))
    with_list, _ = occ.check(r, capture=str(cap), changed=["tools/store.py"])
    without, _ = occ.check(r, capture=str(cap))
    assert any(p.startswith("[changes] tools/store.py uses a database") for p in with_list)
    assert not any("tools/store.py uses a database" in p for p in without)


def test_the_change_aware_check_reads_the_capture_even_when_nothing_runs_on_its_own(tmp_path):
    """A library repo with no scheduled job still has its changed database file checked against the capture: a test that emitted that file's db span passes it (research 69619)."""
    r = repo(tmp_path, {"tools/store.py": DB_CODE, "otel-contract.toml":
                        '[repo]\nname = "x"\nhas_database = true\ncalls_llm = false\nserves_pages = false\n'})
    cap = tmp_path / "cap.json"
    cap.write_text(json.dumps({"capture": "ci-kit-otel", "version": 1, "spans": [db_span()], "metrics": [], "logs": [], "leaks": []}))
    problems, _ = occ.check(r, capture=str(cap), changed=["tools/store.py"])
    assert not any(p.startswith("[changes]") for p in problems)


def test_the_action_reads_the_prs_files_and_fails_closed_without_permission_after_a_dated_transition():
    """The otel-contract job lists the PR's changed files through the API and hands them to the checker; without pull-requests: read it warns until 2026-11-14 and fails with a clear message from then, instead of silently checking nothing (research 69619)."""
    text = (ROOT / "action.yml").read_text()
    assert "pulls/$PR_NUMBER/files" in text and "needs permissions pull-requests: read" in text
    assert 'echo "CI_KIT_OTEL_CHANGED=$RUNNER_TEMP/changed.txt" >> "$GITHUB_ENV"' in text
    assert '\\< "2026-11-14" ]' in text and "exit 1" in text.split("2026-11-14")[-1].split("\n    - name:")[0]


def test_ci_kit_gives_its_otel_contract_job_permission_to_read_the_prs_files():
    """ci-kit's own otel-contract job has pull-requests: read, so the change-aware check runs on its own pull requests (research 69619)."""
    import yaml
    job = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())["jobs"]["otel-contract"]
    assert job["permissions"].get("pull-requests") == "read"
