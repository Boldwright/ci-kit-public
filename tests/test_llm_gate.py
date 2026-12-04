"""LLM gate: cited LLM output is checked before anyone sees it; a judge only flags; GenAI telemetry is metadata only.

Client A #20, Research Gate 69730. Ported 2026-10-31 from client-a/ci-kit-fork 5864225, with synthetic sources about
appointment pricing in place of Client A's tax rates.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import llm_gate as lg  # noqa: E402

SOURCES = [{"claim": "A full groom for a large dog costs 7.65% more in 2026, at 85.50 per visit."},
           {"claim": "The salon books 31,500 appointments a year across its locations."}]


def test_an_output_whose_figures_are_in_the_sources_it_cites_passes():
    """Every figure on a citing sentence appears in the source it cites, and every [n] exists, so the output passes (research 69730)."""
    v = lg.gate("A large-dog groom rose 7.65% [1]. The salon books 31,500 appointments a year [2].", SOURCES)
    assert v.passed and v.problems == []


def test_a_figure_not_in_its_cited_source_blocks():
    """A number the cited source does not hold blocks the output: the figure-to-citation check (research 69730)."""
    v = lg.gate("A large-dog groom rose 7.75% [1].", SOURCES)
    assert not v.passed and any("7.75%" in p for p in v.problems)


def test_a_citation_to_a_source_that_does_not_exist_blocks():
    """A [n] past the sources given is a citation to nothing and blocks the output (citation existence, research 69730)."""
    v = lg.gate("Prices rose in 2026 [3].", SOURCES)
    assert not v.passed and any("only 2 sources" in p for p in v.problems)


def test_a_judge_flag_never_passes_a_blocked_output_or_blocks_a_passing_one():
    """An LLM judge's notes are carried as flags only: they cannot pass an output the checks block, nor block one they pass (research 69730: judges flag, deterministic checks decide)."""
    blocked = lg.gate("A large-dog groom rose 9.9% [1].", SOURCES, judge_flags=["looks fine to me"])
    assert not blocked.passed and blocked.flags == ["looks fine to me"]
    fine = lg.gate("A large-dog groom rose 7.65% [1].", SOURCES, judge_flags=["tone is curt"])
    assert fine.passed and fine.flags == ["tone is curt"]


ENTRIES = {"tools/drafter.py": {"files": ["tools/drafter.py"], "llm": ["tools/drafter.py imports anthropic"]}}


def test_code_that_calls_an_llm_needs_an_llm_gate_signal():
    """A repo whose runtime code calls an LLM names tests in [signals.llm_gate] that run its output through the gate (research 69730)."""
    assert any("[signals.llm_gate] is missing" in p for p in lg.contract_problems({}, ENTRIES, {"spans": []}))
    ok = {"signals": {"llm_gate": {"tests": ["tests/test_drafter.py::test_drafts_pass_the_gate"]}}}
    assert lg.contract_problems(ok, ENTRIES, {"spans": []}) == []
    assert lg.contract_problems({}, {"tools/job.py": {"files": [], "llm": []}}, {"spans": []}) == []


@pytest.mark.parametrize("key", ["gen_ai.prompt", "gen_ai.completion.0.content", "gen_ai.input.messages",
                                 "gen_ai.output.messages", "gen_ai.system_instructions"])
def test_a_genai_span_carrying_content_fails(key):
    """A GenAI span with a prompt, completion, message or instruction attribute fails as a leak: GenAI telemetry is metadata only (research 69730)."""
    span = {"scope": "tools.drafter", "name": "chat", "attributes": {"gen_ai.provider.name": "anthropic", key: "<redacted>"}}
    ok = {"signals": {"llm_gate": {"tests": ["t::x"]}}}
    assert any(p.startswith("[leak] GenAI span chat") and key in p for p in lg.contract_problems(ok, ENTRIES, {"spans": [span]}))
    meta = {"scope": "tools.drafter", "name": "chat", "attributes": {"gen_ai.provider.name": "anthropic",
                                                                    "gen_ai.usage.input_tokens": 12}}
    assert lg.contract_problems(ok, ENTRIES, {"spans": [meta]}) == []


def test_the_contract_runs_the_llm_gate_for_code_that_calls_an_llm(tmp_path):
    """otel-contract asks a repo whose scheduled code calls an LLM for its [signals.llm_gate] (research 69730)."""
    import json
    import check_otel_contract as occ
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / ".github" / "workflows" / "w.yml").write_text(
        'on:\n  schedule: [{cron: "0 6 * * *"}]\njobs:\n  r:\n    runs-on: ubuntu-latest\n    steps:\n      - run: python3 tools/drafter.py\n')
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "drafter.py").write_text("import anthropic\n")
    (tmp_path / "otel-contract.toml").write_text('[repo]\nname = "x"\nhas_database = false\ncalls_llm = true\nserves_pages = false\n')
    cap = tmp_path / "cap.json"
    cap.write_text(json.dumps({"capture": "ci-kit-otel", "version": 1, "spans": [], "metrics": [], "logs": [], "leaks": []}))
    problems, _ = occ.check(tmp_path, capture=str(cap))
    assert any("[signals.llm_gate] is missing" in p for p in problems)


def _llm_repo(tmp_path, contract_extra=""):
    import json
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / ".github" / "workflows" / "w.yml").write_text(
        'on:\n  schedule: [{cron: "0 6 * * *"}]\njobs:\n  r:\n    runs-on: ubuntu-latest\n    steps:\n      - run: python3 tools/drafter.py\n')
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "drafter.py").write_text("import anthropic\n")
    (tmp_path / "otel-contract.toml").write_text('[repo]\nname = "x"\nhas_database = false\ncalls_llm = true\nserves_pages = false\n'
                                                 + contract_extra)
    cap = tmp_path / "cap.json"
    span = {"scope": "tools.drafter", "name": "chat", "kind": "CLIENT", "test": "t::x",
            "attributes": {"gen_ai.provider.name": "anthropic", "gen_ai.input.messages": "<redacted>"}}
    cap.write_text(json.dumps({"capture": "ci-kit-otel", "version": 1, "spans": [span], "metrics": [], "logs": [], "leaks": []}))
    return tmp_path, str(cap)


def test_a_missing_llm_gate_signal_can_be_exempted_but_content_on_a_genai_span_cannot(tmp_path):
    """A repo building its gate can exempt [signals.llm_gate] for 14 days with a tracked issue, but a GenAI span carrying message content still fails: content in telemetry is a leak, not unbuilt work (research 69730)."""
    import datetime
    import check_otel_contract as occ
    r, cap = _llm_repo(tmp_path, '[[exemptions]]\nsignal = "llm_gate"\nreason = "the drafter output runs through llm_gate in the next pull request"\n'
                                 'expires = 2026-11-10\n')
    tracker = lambda s, e: {"number": 4, "state": "open", "url": "https://github.com/o/r/issues/4", "created": False}  # noqa: E731
    problems, _ = occ.check(r, tracker=tracker, today=datetime.date(2026, 10, 31), capture=cap)
    assert not any("[signals.llm_gate] is missing" in p for p in problems)
    assert any(p.startswith("[leak] GenAI span chat") for p in problems)
