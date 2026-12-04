"""The performance check: base vs head from traces. Every test names its research (docs/research/2026-10-28-performance-accuracy-gate.md: Research Gate runs 64170, 64171, 64181).

Ported from client-a/ci-kit-fork 5864225 (tests/test_performance.py) with Boldwright/ci-kit #10; the tests after
"closed on the way in" are new here. All captures are synthetic: span names and durations only, no client data."""
from __future__ import annotations

import ast
import datetime
import json
import pathlib
import re
import subprocess

import pytest
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import perf_compare as pc  # noqa: E402


def cap(tmp_path, name, spans):
    """spans: {span name: [durations ms]} -> a capture file in the plugin's shape."""
    f = tmp_path / f"{name}.json"
    f.write_text(json.dumps({"capture": "ci-kit-otel", "version": 1, "metrics": [], "logs": [],
                             "spans": [{"scope": "m", "name": n, "kind": "CLIENT", "attributes": {}, "status": "UNSET",
                                        "duration_ms": d} for n, ds in spans.items() for d in ds]}))
    return str(f)


STEADY = [10.0, 10.2, 9.9, 10.1, 10.0, 9.8]


def run(tmp_path, base, head, extra=()):
    b = [cap(tmp_path, f"b{i}", s) for i, s in enumerate(base)]
    h = [cap(tmp_path, f"h{i}", s) for i, s in enumerate(head)]
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "perf_compare.py"), "--base", *b, "--head", *h,
                          "--exemptions", str(tmp_path / "perf-exemptions.toml"), *extra],
                         capture_output=True, text=True, timeout=60)
    return out.returncode, out.stdout


def test_an_unchanged_head_passes_with_a_before_after_table(tmp_path):
    """Same work at the same speed passes and prints a before, after and change row per operation (research 64170: report table)."""
    rc, out = run(tmp_path, [{"SELECT": STEADY}] * 2, [{"SELECT": STEADY}] * 2)
    assert rc == 0 and "| `SELECT` | 6 → 6 |" in out and "✅ no regression" in out


def test_one_more_database_call_fails_exactly(tmp_path):
    """The head running an operation one more time than a deterministic base fails: counts are an exact gate (research 64181)."""
    rc, out = run(tmp_path, [{"SELECT": STEADY}] * 2, [{"SELECT": STEADY + [10.0]}] * 2)
    assert rc == 1 and "`SELECT` more work: runs 7 times, base 6" in out


def test_a_slowdown_beyond_the_measured_noise_fails(tmp_path):
    """A median slowdown larger than the A/A noise margin fails (research 64171: margin from same-runner A/A noise)."""
    rc, out = run(tmp_path, [{"SELECT": STEADY}] * 2, [{"SELECT": [x * 1.5 for x in STEADY]}] * 2)
    assert rc == 1 and "`SELECT` slower" in out


def test_a_change_inside_the_noise_passes(tmp_path):
    """A difference smaller than the base's own run-to-run noise passes, so noise is not called a regression (research 64171)."""
    noisy = [10.0, 13.0, 8.0, 12.0, 9.0, 11.0]
    rc, out = run(tmp_path, [{"SELECT": noisy}, {"SELECT": [x * 1.15 for x in noisy]}], [{"SELECT": [x * 1.08 for x in noisy]}] * 2)
    assert rc == 0, out


def test_the_margin_comes_from_the_base_runs_not_a_constant(tmp_path):
    """The same 20% slowdown fails against a quiet base and passes against a noisy one: the margin is measured, never picked by hand (research 64171)."""
    quiet = [{"SELECT": [10.0] * 6}, {"SELECT": [10.05] * 6}]
    loud = [{"SELECT": [10.0] * 6}, {"SELECT": [13.0] * 6}]
    slow = [{"SELECT": [12.0] * 6}] * 2
    assert run(tmp_path, quiet, slow)[0] == 1
    assert run(tmp_path / ".." / tmp_path.name, loud, slow)[0] == 0


def test_too_few_samples_are_reported_not_gated_on_time(tmp_path):
    """An operation with fewer than five samples per run is reported but not gated on time (research 64171: one sample cannot separate noise)."""
    rc, out = run(tmp_path, [{"SELECT": [10.0]}] * 2, [{"SELECT": [30.0]}] * 2)
    assert rc == 0 and "time reported, not gated" in out


def test_a_count_that_varies_between_base_runs_is_not_gated_on_count(tmp_path):
    """A count that differs between the two base runs is nondeterministic and reported, not gated (research 64181)."""
    rc, out = run(tmp_path, [{"SELECT": STEADY}, {"SELECT": STEADY[:5]}], [{"SELECT": STEADY + [10.0]}] * 2)
    assert rc == 0 and "not gated on count" in out


def test_new_and_removed_operations_are_reported_not_failed(tmp_path):
    """An operation only the head runs is new and one it stopped running is gone; neither fails (research 64170)."""
    rc, out = run(tmp_path, [{"SELECT": STEADY, "old": STEADY}] * 2, [{"SELECT": STEADY, "fresh": STEADY}] * 2)
    assert rc == 0 and "🆕" in out and "✅ gone" in out


def test_a_base_with_no_telemetry_makes_the_head_the_baseline(tmp_path):
    """When the base commit emits no telemetry at all, the head's numbers become the baseline instead of a false failure (research 64170)."""
    rc, out = run(tmp_path, [{}] * 2, [{"SELECT": STEADY}] * 2)
    assert rc == 0 and "first measurement" in out


def test_a_head_with_no_telemetry_fails(tmp_path):
    """A head whose tests emitted no spans fails: there is nothing to prove it is no slower (research 64181)."""
    rc, out = run(tmp_path, [{"SELECT": STEADY}] * 2, [{}] * 2)
    assert rc == 1 and "no spans in the head" in out


def _contract(tmp_path, signal="traces", days=7):
    f = tmp_path / "otel-contract.toml"
    exp = datetime.date.today() + datetime.timedelta(days=days)
    f.write_text(f'[[exemptions]]\nsignal = "{signal}"\nreason = "nothing emits spans yet in this synthetic repo"\nexpires = {exp}\n')
    return ["--contract", str(f)]


def test_no_spans_on_either_side_passes_under_a_current_traces_exemption(tmp_path):
    """A repo that emits no telemetry yet passes with "not measured" and the date while otel-contract.toml exempts traces; otel-contract tracks that exemption with an issue (research 67056 for tracked exemptions, research 64181 for the gate)."""
    rc, out = run(tmp_path, [{}] * 2, [{}] * 2, _contract(tmp_path))
    assert rc == 0 and "performance not measured" in out and str(datetime.date.today() + datetime.timedelta(days=7)) in out


@pytest.mark.parametrize("signal,days", [("metrics", 7), ("traces", -1), ("traces", 15)])
def test_no_spans_fails_without_a_current_traces_exemption(tmp_path, signal, days):
    """Without a traces exemption, or with one expired or more than 14 days out, a head with no spans still fails (research 64181, research 67056)."""
    rc, out = run(tmp_path, [{}] * 2, [{}] * 2, _contract(tmp_path, signal, days))
    assert rc == 1 and "no spans in the head" in out


def test_a_head_that_drops_the_base_spans_fails_even_under_a_traces_exemption(tmp_path):
    """The exemption only covers a repo that never emitted: a head that loses spans its base emitted fails (research 64181)."""
    rc, out = run(tmp_path, [{"SELECT": STEADY}] * 2, [{}] * 2, _contract(tmp_path))
    assert rc == 1 and "no spans in the head" in out


def test_a_regression_with_a_complete_current_exemption_passes_and_prints_it_first(tmp_path):
    """An intentional regression passes only with a reasoned, approved, unexpired exemption, printed at the top (research 64170)."""
    later = (datetime.date.today() + datetime.timedelta(days=10)).isoformat()
    (tmp_path / "perf-exemptions.toml").write_text(
        f'[[exemption]]\nspan = "SELECT"\nreason = "the new contract check queries two more catalog views on purpose"\napproved_by = "reviewer-a"\nexpires = "{later}"\n')
    exempt, problems = pc.load_exemptions(tmp_path / "perf-exemptions.toml", datetime.date.today(), _open_issue)
    rows = pc.compare([pc.load(cap(tmp_path, f"b{i}", {"SELECT": STEADY})) for i in range(2)],
                      [pc.load(cap(tmp_path, f"h{i}", {"SELECT": STEADY + [10.0]})) for i in range(2)])
    problems += pc.gate(rows, exempt)
    out = pc.report(rows, exempt, problems)
    assert problems == [] and out.index("Exemptions in this PR") < out.index("| Operation") and "issue [#9]" in out


def _open_issue(kind, key, entry):
    """A stand-in tracker: the exemption has an open issue #9."""
    return {"number": 9, "state": "open", "url": "https://github.com/o/r/issues/9", "created": False}


def test_a_performance_exemption_without_an_issue_or_over_14_days_fails(tmp_path):
    """A performance exemption needs an open tracking issue and an expiry at most 14 days out; without a tracker, or running longer, it fails (research 64970: no self-attested passes; Client A #8)."""
    far = (datetime.date.today() + datetime.timedelta(days=15)).isoformat()
    (tmp_path / "perf-exemptions.toml").write_text(
        f'[[exemption]]\nspan = "SELECT"\nreason = "the new contract check queries two more catalog views on purpose"\napproved_by = "reviewer-a"\nexpires = "{far}"\n')
    _, problems = pc.load_exemptions(tmp_path / "perf-exemptions.toml", datetime.date.today())
    assert any("more than 14 days out" in p for p in problems) and any("no issue tracker" in p for p in problems)
    rc, out = run(tmp_path, [{"SELECT": STEADY}] * 2, [{"SELECT": STEADY + [10.0]}] * 2)
    assert rc == 1 and "no issue tracker" in out


def test_an_expired_short_unapproved_or_stale_exemption_fails(tmp_path):
    """An exemption that is expired, has a short reason, names no approver, or exempts nothing that regressed fails (research 64970: no self-attested passes)."""
    (tmp_path / "perf-exemptions.toml").write_text(
        '[[exemption]]\nspan = "SELECT"\nreason = "too slow"\napproved_by = ""\nexpires = "2020-01-01"\n')
    rc, out = run(tmp_path, [{"SELECT": STEADY}] * 2, [{"SELECT": STEADY}] * 2)
    for words in ("eight words", "names no approver", "expired 2020-01-01", "is stale"):
        assert words in out, words
    assert rc == 1


def test_a_capture_not_from_the_plugin_or_without_durations_is_refused(tmp_path):
    """A capture without the plugin's mark or without span durations is refused, so timings cannot be typed in (research 64970)."""
    good = cap(tmp_path, "good", {"SELECT": STEADY})
    bad = tmp_path / "bad.json"
    bad.write_text(pathlib.Path(good).read_text().replace('"ci-kit-otel"', '"handmade"'))
    assert pc.main(["--base", good, good, "--head", good, good]) == 0   # the same spans pass with the mark
    assert pc.main(["--base", good, good, "--head", str(bad), str(bad)]) == 1
    nodur = tmp_path / "nodur.json"
    nodur.write_text(json.dumps({"capture": "ci-kit-otel", "spans": [{"name": "x"}]}))
    assert pc.main(["--base", str(nodur), str(nodur), "--head", str(nodur), str(nodur)]) == 1


# ── per-test comparison: adding tests is not more work (Client A #34, research 69316) ──────────────

def tcap(tmp_path, name, per_test):
    """per_test: {test id: {span name: [durations ms]}} -> a capture whose spans carry the test that emitted them."""
    f = tmp_path / f"{name}.json"
    spans = [{"scope": "m", "name": n, "kind": "CLIENT", "attributes": {}, "status": "UNSET", "duration_ms": d, "test": t}
             for t, by in per_test.items() for n, ds in by.items() for d in ds]
    f.write_text(json.dumps({"capture": "ci-kit-otel", "version": 1, "metrics": [], "logs": [], "leaks": [], "spans": spans}))
    return str(f)


def trun(tmp_path, base, head):
    b = [tcap(tmp_path, f"b{i}", c) for i, c in enumerate(base)]
    h = [tcap(tmp_path, f"h{i}", c) for i, c in enumerate(head)]
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "perf_compare.py"), "--base", *b, "--head", *h,
                          "--exemptions", str(tmp_path / "none.toml")], capture_output=True, text=True, timeout=60)
    return out.returncode, out.stdout


OLD = {"tests/test_a.py::test_old": {"SELECT": STEADY}}


def test_a_pr_that_adds_tests_is_not_more_work(tmp_path):
    """A PR whose new test calls existing code more often passes: counts come only from tests both sides ran, and the new test is listed (research 69316: suite-level counts mix in changes to the tests themselves)."""
    head = {**OLD, "tests/test_a.py::test_new": {"SELECT": STEADY[:4]}}
    rc, out = trun(tmp_path, [OLD] * 2, [head] * 2)
    assert rc == 0 and "| `SELECT` | 6 → 6 |" in out
    assert "Compared on the 1 tests both base and head ran" in out and "`tests/test_a.py::test_new`" in out


def test_a_shared_test_that_does_more_calls_still_fails(tmp_path):
    """Per-test comparison hides nothing real: when a test both sides ran makes one more call, it is still more work (research 69316, research 64181)."""
    head = {"tests/test_a.py::test_old": {"SELECT": STEADY + [10.0]}, "tests/test_a.py::test_new": {"SELECT": [1.0]}}
    rc, out = trun(tmp_path, [OLD] * 2, [head] * 2)
    assert rc == 1 and "`SELECT` more work: runs 7 times, base 6" in out


def test_a_shared_test_that_gets_slower_still_fails(tmp_path):
    """A slowdown in a test both sides ran still fails beyond the noise margin, with new tests left out (research 69316, research 64171)."""
    head = {"tests/test_a.py::test_old": {"SELECT": [x * 3 for x in STEADY]}, "tests/test_a.py::test_new": {"SELECT": [1.0] * 6}}
    rc, out = trun(tmp_path, [OLD] * 2, [head] * 2)
    assert rc == 1 and "slower" in out


def test_spans_outside_any_test_always_count(tmp_path):
    """Spans emitted during session setup (no test id) are compared too, so work moved out of tests cannot hide (research 69316)."""
    base = {"": {"SETUP": STEADY}, **OLD}
    head = {"": {"SETUP": STEADY + [10.0]}, **OLD}
    rc, out = trun(tmp_path, [base] * 2, [head] * 2)
    assert rc == 1 and "`SETUP` more work" in out


def test_captures_without_test_ids_compare_the_whole_session(tmp_path):
    """Captures from an older plugin carry no test ids: the whole session is compared as before, so nothing is skipped silently (research 69316)."""
    rc, out = run(tmp_path, [{"SELECT": STEADY}] * 2, [{"SELECT": STEADY + [10.0]}] * 2)
    assert rc == 1 and "more work" in out and "Compared on the" not in out


def test_every_test_here_cites_its_research():
    """Every performance test names the research run behind its rule, and that research is saved in docs/research (Thor 2026-10-28)."""
    tree = ast.parse(pathlib.Path(__file__).read_text())
    for fn in (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")):
        if fn.name != "test_every_test_here_cites_its_research":
            assert re.search(r"research \d{5,}", ast.get_docstring(fn) or ""), fn.name
    assert (ROOT / "docs" / "research" / "2026-10-28-performance-accuracy-gate.md").is_file()
    assert (ROOT / "docs" / "research" / "69316-perf-per-test.md").is_file()
    assert (ROOT / "docs" / "research" / "124467-perf-minimum-effect.md").is_file()


SUB_MS = [0.34, 0.33, 0.35, 0.34, 0.34, 0.33, 0.35, 0.34, 0.34]


def test_a_sub_millisecond_slowdown_under_the_minimum_effect_is_reported_not_failed(tmp_path):
    """Client A #789's case: 0.34 to 0.43 ms is +25% past a tight margin but under the 1 ms minimum effect, so it is reported with a note, not failed (research 124467: relative threshold plus an absolute minimum effect)."""
    rc, out = run(tmp_path, [{"build": SUB_MS}] * 2, [{"build": [x + 0.09 for x in SUB_MS]}] * 2)
    assert rc == 0, out
    assert "under the 1 ms minimum effect: reported, not gated" in out


def test_a_slowdown_of_a_millisecond_or_more_still_fails_however_short_the_base(tmp_path):
    """A sub-millisecond operation that becomes a millisecond or more slower still fails: the floor is an absolute effect, not a free pass for short spans (research 124467)."""
    rc, out = run(tmp_path, [{"build": SUB_MS}] * 2, [{"build": [x + 1.2 for x in SUB_MS]}] * 2)
    assert rc == 1 and "`build` slower" in out


def test_a_sub_millisecond_operation_that_runs_more_often_still_fails(tmp_path):
    """Counts stay exact at every size: one more call of a 0.3 ms operation fails as more work (research 124467, research 64181)."""
    rc, out = run(tmp_path, [{"build": SUB_MS}] * 2, [{"build": SUB_MS + [0.34]}] * 2)
    assert rc == 1 and "`build` more work" in out


# ── closed on the way in (Boldwright/ci-kit #10) ────────────────────────────

def test_a_base_run_with_no_spans_next_to_one_with_spans_fails(tmp_path):
    """When one base run emitted spans and the other none, the check fails instead of calling every count nondeterministic and every median too small, which would turn the gate off (research 64171: the A/A pair is the noise floor, so both halves must exist)."""
    rc, out = run(tmp_path, [{"SELECT": STEADY}, {}], [{"SELECT": STEADY + [10.0] * 3}] * 2)
    assert rc == 1 and "the base runs disagree" in out


def test_a_head_run_with_no_spans_next_to_one_with_spans_fails(tmp_path):
    """When one head run emitted spans and the other none, the check fails: the tests did not run the same way twice, so nothing can be compared (research 64171)."""
    rc, out = run(tmp_path, [{"SELECT": STEADY}] * 2, [{"SELECT": STEADY}, {}])
    assert rc == 1 and "the head runs disagree" in out


def _exempt(tmp_path, days=10):
    later = (datetime.date.today() + datetime.timedelta(days=days)).isoformat()
    path = tmp_path / "perf-exemptions.toml"
    path.write_text(f'[[exemption]]\nspan = "SELECT"\nreason = "the new contract check queries two more catalog views on purpose"\n'
                    f'approved_by = "reviewer-a"\nexpires = "{later}"\n')
    return path


def test_a_performance_exemption_whose_issue_was_closed_fails(tmp_path):
    """Closing the exemption's issue means the work is done, so an exemption still listed with a closed issue fails (research 67056: an exemption is tracked until a later PR removes it)."""
    closed = lambda kind, key, entry: {"number": 9, "state": "closed", "url": "https://github.com/o/r/issues/9", "created": False}  # noqa: E731
    _, problems = pc.load_exemptions(_exempt(tmp_path), datetime.date.today(), closed)
    assert any("issue #9 is closed" in p for p in problems)
    assert pc.load_exemptions(_exempt(tmp_path), datetime.date.today(), _open_issue)[1] == []


def test_a_performance_exemption_whose_issue_cannot_be_found_or_opened_fails(tmp_path):
    """A tracker that errors (no issues: write, no repository) leaves the exemption untracked, and it fails (research 67056: an untracked exemption is not allowed)."""
    def broken(kind, key, entry):
        raise PermissionError("403")
    _, problems = pc.load_exemptions(_exempt(tmp_path), datetime.date.today(), broken)
    assert any("could not be found or opened (PermissionError)" in p for p in problems)


def test_a_performance_exemption_expiring_in_exactly_14_days_is_allowed(tmp_path):
    """The 14-day cap is inclusive: an exemption expiring two weeks from today passes and one day more fails (research 67056: re-read at least every 14 days)."""
    assert pc.load_exemptions(_exempt(tmp_path, 14), datetime.date.today(), _open_issue)[1] == []
    assert any("more than 14 days out" in p for p in pc.load_exemptions(_exempt(tmp_path, 15), datetime.date.today(), _open_issue)[1])


# ── pr-summary refuses a hand-typed performance table (Client A #10, research 69793; closed further here) ───────

import check_merge_gate as cmg  # noqa: E402
import check_pr_summary as cps  # noqa: E402
import yaml  # noqa: E402

REPO, BRANCH, HEAD = "Boldwright/x", "feature", "a" * 40
RUN = f"https://github.com/{REPO}/actions/runs/77"
TABLE_BODY = """## In three sentences
We lacked X. This adds Y. It holds.

## Performance and accuracy
| Operation | Before | After | Delta |
|---|---|---|---|
| SELECT orders | 10.1 ms | 10.2 ms | +1% |
{link}
"""


def _runs(run=None, jobs=None, boom=False):
    """A stand-in GitHub API: run 77 with the given fields and jobs."""
    def fetch(path):
        if boom:
            raise TimeoutError("api")
        if path.endswith("/jobs?per_page=100"):
            return {"jobs": jobs if jobs is not None else [{"name": "performance", "conclusion": "success"}]}
        return {"head_branch": BRANCH, "head_sha": HEAD, "conclusion": "success", **(run or {})}
    return fetch


def test_a_performance_table_typed_with_no_run_link_fails():
    """A table in "Performance and accuracy" that links no run is typed by hand, not measured, and fails, offline and in CI alike (research 69793: manually reported benchmark numbers are often irreproducible)."""
    body = TABLE_BODY.format(link="Measured on my laptop.")
    assert any("links no run that measured it" in p for p in cps.perf_table_problems(body))
    assert any("links no run that measured it" in p for p in cps.perf_table_problems(body, REPO, BRANCH, HEAD, _runs()))


def test_any_table_shape_counts_not_only_before_after_delta():
    """A table with other headings (base and head, as the check's own report prints) still needs its run, so renaming the columns does not dodge the rule (research 69793)."""
    body = "## Performance and accuracy\n| Span | Runs base → head |\n|---|---|\n| `SELECT` | 6 → 6 |\n"
    assert any("links no run that measured it" in p for p in cps.perf_table_problems(body))


def test_a_table_linking_its_run_passes_offline_and_when_the_run_checks_out():
    """A table linking a run of this repository, branch and head commit whose performance job passed is accepted (research 69793: a link lets the reviewer see how and where it was measured)."""
    body = TABLE_BODY.format(link=f"Measured by the performance job in {RUN}.")
    assert cps.perf_table_problems(body) == []
    assert cps.perf_table_problems(body, REPO, BRANCH, HEAD, _runs()) == []


@pytest.mark.parametrize("why,fetch,repo", [
    ("belongs to Boldwright/x, not Other/repo", _runs(), "Other/repo"),
    ("not this pull request's branch", _runs({"head_branch": "main"}), REPO),
    ("not this pull request's head", _runs({"head_sha": "b" * 40}), REPO),
    ("no `performance` job that passed", _runs(jobs=[{"name": "performance", "conclusion": "failure"}]), REPO),
    ("no `performance` job that passed", _runs(jobs=[{"name": "pytest", "conclusion": "success"}]), REPO),
    ("could not be looked up (TimeoutError)", _runs(boom=True), REPO),
])
def test_in_ci_a_linked_run_that_did_not_measure_this_head_fails(why, fetch, repo):
    """In CI the linked run is looked up: another repository's run, another branch's, an older commit's, one without a passed performance job, or one that cannot be read does not prove the table (Client A accepts any link of that shape; research 69793)."""
    body = TABLE_BODY.format(link=f"From {RUN}.")
    problems = cps.perf_table_problems(body, repo, BRANCH, HEAD, fetch)
    assert len(problems) == 1 and why in problems[0]


def test_a_section_may_point_at_the_performance_job_instead_of_a_table():
    """With no table, "Performance and accuracy" may point at the performance job of the run linked above, whose Summary page has the table the check wrote; with neither that, a table nor "not measured" and why it fails (research 69793)."""
    base = "## Performance and accuracy\n{txt}\n"
    pointed = base.format(txt="Measured by the performance job of the run linked above, base against head in ABBA order.")
    assert not any(p.startswith("\"Performance and accuracy\"") for p in cps.report_problems(pointed))
    vague = base.format(txt="It should be about as fast as it was before this change landed here.")
    assert any("does not point at the performance job" in p for p in cps.report_problems(vague))


def test_pr_summary_runs_the_table_rule_and_keeps_writing_its_own_run_link(tmp_path, monkeypatch, capsys):
    """pr-summary fails a description whose performance table links no run, and the run line it writes itself (ci-kit #22) is still added, so the earlier behaviour holds (research 69793)."""
    body = tmp_path / "b.md"
    body.write_text(TABLE_BODY.format(link="Typed in by hand."))
    monkeypatch.setenv("GITHUB_WORKSPACE", str(tmp_path))
    assert cps.main(["--body", str(body)]) == 1
    assert "links no run that measured it" in capsys.readouterr().out
    linked = cps.with_run_link(TABLE_BODY.format(link=""), f"https://github.com/{REPO}/actions/runs/5", HEAD)
    assert "<!-- ci-kit:run -->Tested in [this run]" in linked


# ── merge-gate requires performance; only a push or schedule may skip it (research 66559) ─────────────────

def _all_pass(**over):
    return {n: {"result": "success"} for n in ("tests", *cmg.REQUIRED)} | {k: {"result": v} for k, v in over.items()}


def test_merge_gate_requires_the_performance_check():
    """A repo whose merge-gate leaves performance out of needs fails, so no repo can quietly drop it (research 66559: a fixed central set of required checks)."""
    results = {k: v for k, v in _all_pass().items() if k != "performance"}
    assert any("`performance` is not in this merge-gate's needs" in p for p in cmg.problems(results))


@pytest.mark.parametrize("event", ["push", "schedule", "workflow_dispatch"])
def test_a_skipped_performance_check_is_allowed_only_without_a_pull_request(event):
    """On a push, schedule or manual run there is no base to compare, so a skipped performance job is allowed; on a pull request the same skip fails, and no other job may skip on a push (research 66559: skipped must not count as passed)."""
    skipped = _all_pass(performance="skipped")
    assert cmg.problems(skipped, event=event) == []
    assert cmg.problems(skipped, event="pull_request") == ["`performance` did not pass (skipped)"]
    assert cmg.problems(_all_pass(security="skipped"), event=event) == ["`security` did not pass (skipped)"]
    assert cmg.problems(_all_pass(performance="failure"), event=event) == ["`performance` did not pass (failure)"]


def test_merge_gate_reads_the_event_from_github_and_fails_closed_without_it(monkeypatch, capsys):
    """merge-gate takes the event from GITHUB_EVENT_NAME, marks an allowed skip ➖ (never ✅ or ❌), and with no event treats the skip as a failure (research 66559)."""
    monkeypatch.delenv("GITHUB_WORKFLOW_REF", raising=False)
    monkeypatch.setenv("RESULTS", json.dumps(_all_pass(performance="skipped")))
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    assert cmg.main() == 0
    row = next(l for l in capsys.readouterr().out.splitlines() if l.startswith("| performance |"))
    assert "➖" in row and "allowed" in row and "✅" not in row
    monkeypatch.delenv("GITHUB_EVENT_NAME")
    assert cmg.main() == 1 and "`performance` did not pass (skipped)" in capsys.readouterr().out


# ── the action step and ci-kit's own job (research 64171: one runner, ABBA order) ──────────────────────────

ACTION = yaml.safe_load((ROOT / "action.yml").read_text())
CI = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())


def _perf_step():
    return next(s for s in ACTION["runs"]["steps"] if s.get("if") == "inputs.check == 'performance'")


def test_the_action_runs_base_head_head_base_in_one_step():
    """The performance step runs the tests base, head, head, base in one step on one runner and compares those four captures (research 64171: same-runner differencing and mirrored order cancel drift)."""
    run_ = _perf_step()["run"]
    assert 'run base1 "$base"; run head1 .; run head2 .; run base2 "$base"' in run_
    assert '--base "$out/base1.json" "$out/base2.json" --head "$out/head1.json" "$out/head2.json"' in run_


def test_the_action_moves_the_base_out_of_the_workspace_before_the_tests():
    """The base checkout is moved out of the workspace first, so a test command without a path never collects the base's tests as the head's (research 64171: the A/A pair must measure only the base)."""
    run_ = _perf_step()["run"]
    assert run_.index('mv "$BASE_PATH" "$base"') < run_.index("detect_runtime") < run_.index("run base1")


def test_the_action_gives_the_performance_step_a_token_for_exemption_issues():
    """The performance step passes the job token so each perf-exemptions.toml entry can find or open its tracking issue (research 67056)."""
    assert _perf_step()["env"]["GH_TOKEN"] == "${{ inputs.github-token }}"


def test_ci_kit_gates_on_its_own_performance_job_with_planted_regressions():
    """ci-kit's merge-gate needs its performance job, which runs on pull requests and requires the unchanged stand-in to pass and both planted regressions to fail for their own reason (research 64181: prove the check catches what it claims)."""
    job = CI["jobs"]["performance"]
    assert "performance" in CI["jobs"]["merge-gate"]["needs"] and job["if"] == "github.event_name == 'pull_request'"
    names = [s.get("name", s.get("id", "")) for s in job["steps"]]
    assert "Control: an unchanged head passes" in names
    checks = {s["id"]: s for s in job["steps"] if s.get("id") in ("more-work", "slower")}
    assert set(checks) == {"more-work", "slower"} and all(s.get("continue-on-error") for s in checks.values())
    runs = " ".join(s.get("run", "") for s in job["steps"])
    assert "more work: runs 24 times, base 12" in runs and "slower: median" in runs


def test_the_stand_in_repo_runs_on_its_own_and_emits_enough_spans_to_gate_time():
    """The synthetic stand-in repo is detected as runtime (a scheduled workflow starts app.py) and its one test makes at least five calls, so the job exercises both the count and the time gate (research 64171: five samples per run)."""
    import detect_runtime
    fixture = ROOT / "tests" / "fixtures" / "perf-repo"
    assert list(detect_runtime.detect(fixture)["entrypoints"]) == ["app.py"]
    assert "range(12)" in (fixture / "tests" / "test_app.py").read_text() and pc.MIN_SAMPLES <= 12
