"""Test clients: every repo runs a unit test on each roster client of the client types it serves (Client A #36).

Ported 2026-10-31 from client-a/ci-kit-fork 5864225, with Client A's tax return types replaced by Boldwright's client
types. Research Gate 69441: the roster is a category-partition list of ids (client type, states, kinds of testing). No
study gives a number of records per category, so the rule is policy: each listed client of a declared type, at least
once.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_otel_contract as occ  # noqa: E402
import otel_capture  # noqa: E402
import client_roster as tc  # noqa: E402

ROSTER = tc.load()


def ids_of(rt):
    return [cl["id"] for cl in ROSTER["client"] if cl["client_type"] == rt]


def repo(tmp_path, copy=True):
    (tmp_path / "tests").mkdir(exist_ok=True)
    if copy:
        (tmp_path / "tests" / "test-clients.toml").write_bytes(tc.ROSTER.read_bytes())
    return tmp_path


def cap(*tenants, test="tests/test_x.py::test_runs_on_client"):
    return {"spans": [{"name": "work", "attributes": {"bw.tenant.id": t}, "test": test} for t in tenants]}


def test_the_shipped_roster_is_synthetic_ids_and_categories_with_every_client_type():
    """The kit's roster is well formed (unique ids shaped like ids, known client types, testing kinds, two-letter states, a synthetic source) and has at least one client of every client type it lists (research 69441)."""
    assert tc.roster_problems(ROSTER) == []
    assert ROSTER["client_types"] and all(ids_of(rt) for rt in ROSTER["client_types"])
    assert {cl["source"] for cl in ROSTER["client"]} == {"synthetic"}


@pytest.mark.parametrize("field,value,words", [
    ("id", "900-12-3456", "is not an id"),
    ("id", "Jane-Doe", "is not an id"),
    ("client_type", "casino", "is not one of"),
    ("testing", ["guessing"], "testing must name kinds"),
    ("testing", [], "testing must name kinds"),
    ("states", ["Wisconsin"], "two-letter codes"),
    ("source", "real-client", "source must be one of"),
    ("source", "taxdome-test", "source must be one of"),
])
def test_a_roster_client_that_breaks_the_shape_is_refused(field, value, words):
    """A roster client whose id is a name or an SSN, whose client type or testing kind is unknown, whose states are not codes or whose source is not synthetic is refused, so the roster stays made-up ids and categories (research 69441)."""
    bad = {**ROSTER, "client": [{**ROSTER["client"][0], field: value}]}
    assert any(words in p for p in tc.roster_problems(bad))


def test_a_client_listed_twice_is_refused():
    """The same id twice in the roster is refused: each test client is one entry."""
    bad = {**ROSTER, "client": [ROSTER["client"][0], ROSTER["client"][0]]}
    assert any("listed twice" in p for p in tc.roster_problems(bad))


def test_a_repo_that_tests_every_client_of_its_types_passes(tmp_path):
    """A repo declaring dental whose tests ran client work for every dental roster client passes, and the report names the type with all clients tested (research 69441)."""
    problems, report, _ = tc.check(repo(tmp_path), {"clients": {"client_types": ["dental"]}}, cap(*ids_of("dental")))
    assert problems == []
    assert any(line.startswith("| dental |") and "✅" in line for line in report)


def test_a_roster_client_no_test_ran_fails_by_name(tmp_path):
    """A roster client of a declared client type that no test ran is named in the failure, so a unit test runs on each one (Thor 2026-10-30, research 69441)."""
    first, *rest = ids_of("grooming")
    problems, _, _ = tc.check(repo(tmp_path), {"clients": {"client_types": ["grooming"]}}, cap(*rest))
    assert any(first in p and "no test ran client work" in p for p in problems)


def test_client_work_outside_any_test_does_not_count(tmp_path):
    """A span carrying a client's tenant but emitted outside any test (setup, import) does not count as a unit test on that client."""
    problems, _, _ = tc.check(repo(tmp_path), {"clients": {"client_types": ["training"]}}, cap(*ids_of("training"), test=""))
    assert any("no test ran client work" in p for p in problems)


def test_a_made_up_client_in_a_test_fails(tmp_path):
    """A test that emits a bw.tenant.id no roster client has fails: tests run on the roster's test clients, never a made-up client."""
    problems, _, _ = tc.check(repo(tmp_path), {"clients": {"client_types": ["training"]}}, cap(*ids_of("training"), "c-00042"))
    assert any("c-00042" in p and "no roster client" in p for p in problems)


@pytest.mark.parametrize("spec,words", [
    (None, "[clients] is missing"),
    ({}, "lists no client_types"),
    ({"client_work": False, "client_types": ["dental"]}, "pick one"),
    ({"client_types": ["casino"]}, "are not roster types"),
    ({"return_types": ["1040"]}, "lists no client_types"),
])
def test_a_missing_or_contradictory_clients_declaration_fails(tmp_path, spec, words):
    """[clients] must exist and say either which roster client types the repo does client work for or client_work = false, never both and never an unknown type; Client A's return_types key is not read."""
    c = {} if spec is None else {"clients": spec}
    problems, _, _ = tc.check(repo(tmp_path), c, cap())
    assert any(words in p for p in problems)


def test_a_missing_or_stale_roster_copy_fails(tmp_path):
    """The repo's tests/test-clients.toml must be byte-equal to the kit's roster, so the tests parametrize over the same clients the check requires: missing or edited, it fails."""
    problems, _, _ = tc.check(repo(tmp_path, copy=False), {"clients": {"client_work": False}}, cap())
    assert any("is missing" in p for p in problems)
    (tmp_path / "tests" / "test-clients.toml").write_text(tc.ROSTER.read_text() + "\n# local edit\n")
    problems, _, _ = tc.check(tmp_path, {"clients": {"client_work": False}}, cap())
    assert any("differs from the kit's" in p for p in problems)


def test_a_repo_without_client_work_that_emits_a_tenant_fails(tmp_path):
    """client_work = false is checked against the capture: a test that emitted client work for a roster client fails, so the declaration cannot hide client work."""
    problems, _, cw = tc.check(repo(tmp_path), {"clients": {"client_work": False}}, cap(ids_of("dental")[0]))
    assert cw is False and any("client_work = false" in p for p in problems)
    problems, _, _ = tc.check(tmp_path, {"clients": {"client_work": False}}, cap())
    assert problems == []


def test_a_repo_without_client_work_needs_no_d6_test():
    """With client_work = false, diagnosability D6 (the tenant on spans and logs) is not required, while D1 to D5 and D7 still are; a repo with client work still needs D6."""
    spec = {"tests": ["t::a"], "covers": {r: ["t::a"] for r in occ.DIAGNOSABILITY if r != "D6"}}
    assert occ.diagnosability_problems(spec, client_work=False) == []
    assert any("D6 names no test" in p for p in occ.diagnosability_problems(spec, client_work=True))


def test_the_capture_keeps_the_tenant_id_value():
    """The capture keeps bw.tenant.id values (an id by construction) so the check can match them to roster clients; other attribute values stay redacted."""
    assert otel_capture._value("bw.tenant.id", "syn-dental-001") == "syn-dental-001"
    assert otel_capture._value("client.note", "anything") == "<redacted>"


def test_client_type_and_state_pairs_are_reported_not_required(tmp_path):
    """The report counts client type and state pairs exercised, and a missing pair alone does not fail: no evidence sets how many pairs a CI gate needs (research 69441)."""
    problems, report, _ = tc.check(repo(tmp_path), {"clients": {"client_types": ["grooming"]}}, cap(*ids_of("grooming")))
    assert problems == [] and any("pairs exercised" in line for line in report)


def test_every_roster_problem_starts_with_clients_so_it_can_be_exempted(tmp_path):
    """Every problem the roster check reports starts with [clients], the prefix an [[exemptions]] entry for clients lifts while a repo adopts the roster (research 69441)."""
    problems, _, _ = tc.check(repo(tmp_path, copy=False), {"clients": {"client_types": ["grooming"]}}, cap("c-00042"))
    assert len(problems) >= 3 and all(p.startswith("[clients]") for p in problems)
